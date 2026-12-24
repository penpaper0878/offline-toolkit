"""Single sign-on (IDN-013): the organisation's provider settings, and a sign-in from the button to the session.

1. **Start** (``POST /auth/sso/start``, the email typed): the email's domain names the organisation whose provider signs it in. The
   browser gets a signed cookie holding a fresh state, nonce and PKCE verifier, and the provider's address to go to.
2. **Callback** (``GET /auth/sso/callback``, from the provider): the state must match the cookie's, the code is exchanged for the
   ID token, which is verified (``oidc.py``); the person is found by the provider's subject, else by the verified email (and linked),
   else given an account where the organisation allows it. The browser is sent to the client's ``/sso`` with a one-time ticket
   of two minutes, or back to the sign-in page with the reason's code. Nothing here sets the session: the callback is a cross-site
   navigation, and the session cookie is SameSite=Strict.
3. **Finish** (``POST /auth/sso/finish``, the ticket, from the client): as after a right password, a code is asked for where the
   account has two-factor sign-in, a set-up where the organisation requires it, or the session begins. Single sign-on replaces the
   password, not the second factor (D92).
"""

from __future__ import annotations

import hmac
import logging
import secrets
import uuid
from datetime import timedelta
from typing import Any

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import jws, security
from app.core.database import utcnow
from app.core.errors import Forbidden, Invalid, NotFound, Unauthorized
from app.modules.identity import oidc, roles
from app.modules.identity.audit import audit
from app.modules.identity.domain import sso as rules
from app.modules.identity.models import PasswordLink, SsoConfig, User
from app.modules.identity.permissions import Role
from app.modules.identity.schemas import SsoIn, TokenPair, TwoFactorChallenge, TwoFactorSetUpChallenge
from app.modules.identity.service import _issue_tokens, second_step

log = logging.getLogger("clp.sso")
STATE_COOKIE = "clp_sso"
STATE_PATH = "/api/v1/auth/sso"
TICKET = timedelta(minutes=2)
PURPOSE = "sso"


def redirect_uri(base: str) -> str:
    """Where the provider sends the browser back: registered at the provider as the client's redirect URI."""
    return f"{base.rstrip('/')}/api/v1/auth/sso/callback"


def config_of(db: Session, org_id: uuid.UUID) -> SsoConfig | None:
    return db.scalar(select(SsoConfig).where(SsoConfig.org_id == org_id))


def any_enabled(db: Session) -> bool:
    return db.scalar(select(SsoConfig.id).where(SsoConfig.enabled.is_(True)).limit(1)) is not None


def settings_out(db: Session, org_id: uuid.UUID, base: str) -> dict[str, Any]:
    c = config_of(db, org_id)
    out: dict[str, Any] = {"redirect_uri": redirect_uri(base), "enabled": False, "provider_name": "", "issuer": "", "client_id": "",
                           "client_secret_set": False, "domains": [], "create_accounts": False, "default_role": Role.VIEWER.value,
                           "updated_at": None}
    if c is not None:
        out.update(enabled=c.enabled, provider_name=c.provider_name, issuer=c.issuer, client_id=c.client_id, client_secret_set=bool(c.client_secret),
                   domains=list(c.domains), create_accounts=c.create_accounts, default_role=c.default_role, updated_at=c.updated_at)
    return out


def save(db: Session, actor: User, data: SsoIn) -> SsoConfig:
    """The owner's settings. Turning single sign-on on reads the provider's discovery document first, so a provider that cannot be
    reached is not offered on the sign-in page. The client secret is kept unless a new one is given (an empty one clears it)."""
    c = config_of(db, actor.org_id)
    domains = rules.clean_domains(data.domains)
    others = db.scalars(select(SsoConfig.domains).where(SsoConfig.org_id != actor.org_id, SsoConfig.enabled.is_(True)))
    taken = {d for ds in others for d in ds}
    problems = rules.settings_problems(data.issuer, data.client_id, domains, taken, oidc.loopback_http())
    try:
        given = roles.assignment_for(db, actor.org_id, data.default_role)
        if given.role == Role.OWNER.value:
            problems.append("Single sign-on does not make owners: choose another role for the accounts it makes.")
    except (Invalid, NotFound):
        problems.append("Choose a role of the organisation for the accounts single sign-on makes.")
        given = None
    if problems:
        raise Invalid(" ".join(problems))
    assert given is not None
    issuer = data.issuer.strip()
    if data.enabled:
        try:
            oidc.discover(issuer, refresh=True)
        except oidc.OidcError as e:
            raise Invalid(f"The provider could not be read, so single sign-on stays off: {e.detail}.") from None
    was_on = bool(c and c.enabled)
    if c is None:
        c = SsoConfig(org_id=actor.org_id, client_secret="")
        db.add(c)
    c.enabled, c.provider_name, c.issuer, c.client_id = data.enabled, " ".join(data.provider_name.split()), issuer, data.client_id.strip()
    c.domains, c.create_accounts, c.default_role = domains, data.create_accounts, data.default_role
    if data.client_secret is not None:
        c.client_secret = data.client_secret.strip()
    db.flush()
    name = c.provider_name or "the provider"
    state = ("turned on" if not was_on else "changed") if c.enabled else ("turned off" if was_on else "saved, off")
    made = f"; accounts made as {given.label}" if c.create_accounts else "; no accounts made"
    audit(db, actor, "organization.sso_updated", "organization", actor.org_id,
          f"Single sign-on with {name} {state} for {', '.join(domains)}{made}", {"enabled": c.enabled, "issuer": issuer, "domains": domains})
    return c


def test(issuer: str) -> dict[str, Any]:
    try:
        return oidc.summary(issuer)
    except oidc.OidcError as e:
        raise Invalid(f"The provider could not be read: {e.detail}.") from None


# ----------------------------------------------------------------------------------------------------------------- signing in


def start(db: Session, email: str, base: str) -> tuple[str, str, str]:
    """(the provider's address to go to, the state cookie, the provider's name) for the email's organisation."""
    domain = rules.domain_of(email)
    configs = db.scalars(select(SsoConfig).where(SsoConfig.enabled.is_(True))).all() if domain else []
    c = next((x for x in configs if domain in x.domains), None)
    if c is None:
        raise NotFound(f"Single sign-on is not set up for {domain or 'this address'}. Sign in with your password.")
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    verifier, challenge = jws.pkce_pair()
    try:
        url = oidc.authorization_url(c, redirect_uri(base), state, nonce, challenge, email.strip().lower())
    except oidc.OidcError as e:
        log.warning("single sign-on could not start: %s", e.detail)
        raise Invalid(rules.ERRORS["provider"]) from None
    cookie = security.create_sso_state({"st": state, "nn": nonce, "pv": verifier, "org": str(c.org_id)})
    return url, cookie, c.provider_name or "your organisation's provider"


class _Refused(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def callback(db: Session, params: dict[str, str], cookie: str | None, base: str) -> str:
    """Where to send the browser back from the provider: the client's ``/sso`` with a ticket, or the sign-in page with why not."""
    home = base.rstrip("/")
    try:
        user = _signed_in(db, params, cookie, base)
    except _Refused as e:
        return f"{home}/login#sso_error={e.code}"
    token = secrets.token_urlsafe(32)
    db.add(PasswordLink(user_id=user.id, purpose=PURPOSE, token_hash=security.digest(token), expires_at=utcnow() + TICKET))
    return f"{home}/sso#ticket={token}"


def _signed_in(db: Session, params: dict[str, str], cookie: str | None, base: str) -> User:
    if params.get("error"):
        raise _Refused("cancelled")
    try:
        state = security.decode_sso_state(cookie or "")
    except jwt.PyJWTError:
        raise _Refused("expired") from None
    if not hmac.compare_digest(params.get("state", ""), state["st"]):
        raise _Refused("expired")
    c = config_of(db, uuid.UUID(state["org"]))
    if c is None or not c.enabled:
        raise _Refused("off")
    if not params.get("code"):
        raise _Refused("cancelled")
    try:
        claims = oidc.sign_in(c, params["code"], state["pv"], state["nn"], redirect_uri(base))
    except oidc.OidcError as e:
        log.warning("single sign-on refused: %s", e.detail)
        raise _Refused(e.code) from None
    problem, email = rules.email_problem(claims, c.domains)
    if problem:
        raise _Refused(problem)
    return _account(db, c, claims, email)


def _account(db: Session, c: SsoConfig, claims: dict[str, Any], email: str) -> User:
    """The person the provider vouches for: known by its subject, else by the email (linked now), else a new account where the
    organisation makes them. Another organisation's account is no account here."""
    key = rules.subject_key(c.issuer, claims["sub"])
    user = db.scalar(select(User).where(User.sso_subject == key))
    if user is None:
        user = db.scalar(select(User).where(User.email == email))
        if user is not None:
            if user.org_id != c.org_id:
                raise _Refused("no_account")
            if user.sso_subject is not None:
                raise _Refused("other_identity")
            joined = user.invited
            user.sso_subject = key
            audit(db, user, "user.sso_linked", "user", user.id,
                  f"{user.full_name} signed in with single sign-on for the first time" + (", accepting the invitation" if joined else ""))
        elif c.create_accounts:
            given = roles.assignment_for(db, c.org_id, c.default_role)
            user = User(org_id=c.org_id, email=email, full_name=rules.display_name(claims, email), designation="", password_hash="", sso_subject=key)
            given.apply(user)
            db.add(user)
            db.flush()
            audit(db, user, "user.created", "user", user.id, f"{user.full_name} joined through single sign-on as {given.label}")
        else:
            raise _Refused("no_account")
    elif user.org_id != c.org_id:
        raise _Refused("no_account")
    if not user.is_active:
        raise _Refused("deactivated")
    return user


def finish(db: Session, ticket: str, user_agent: str = "") -> TokenPair | TwoFactorChallenge | TwoFactorSetUpChallenge:
    """The ticket for the session, or for the second factor's step: single sign-on stands in for the password alone."""
    now = utcnow()
    link = db.scalar(select(PasswordLink).where(PasswordLink.token_hash == security.digest(ticket), PasswordLink.purpose == PURPOSE))
    if link is None or link.used_at is not None or link.expires_at <= now:
        raise Unauthorized("This sign-in has expired. Start again.")
    link.used_at = now
    user = db.get(User, link.user_id)
    if user is None or not user.is_active:
        raise Forbidden("This account is deactivated.")
    step = second_step(user)
    if step is not None:
        return step
    user.failed_logins, user.locked_until, user.last_login_at = 0, None, now
    return _issue_tokens(db, user, user_agent)
