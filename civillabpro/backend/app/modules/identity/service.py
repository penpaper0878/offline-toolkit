"""Identity use cases: registration, login, token rotation, user administration, audit."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import ColumnElement, func, select, update
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import get_settings
from app.core.database import utcnow
from app.core.errors import Conflict, Forbidden, Invalid, Locked, NotFound, Unauthorized
from app.modules.identity.logo import normalise_logo
from app.modules.identity.models import AuditLog, Organization, RefreshToken, User
from app.modules.identity.permissions import Role
from app.modules.identity.schemas import (
    OrganizationUpdate,
    RegisterIn,
    TokenPair,
    TwoFactorChallenge,
    TwoFactorSetUpChallenge,
    UserCreate,
    UserUpdate,
)


def audit(db: Session, user: User, action: str, entity_type: str, entity_id: uuid.UUID | None, summary: str, detail: dict[str, Any] | None = None,
          project_id: uuid.UUID | None = None) -> None:
    """Record a change. ``project_id`` names the project it belongs to, if any: the entry is then shown only to those who may open it."""
    db.add(AuditLog(org_id=user.org_id, user_id=user.id, user_name=user.full_name, action=action, entity_type=entity_type,
                    entity_id=entity_id, project_id=project_id, summary=summary[:300], detail=detail or {}))


def _issue_tokens(db: Session, user: User, user_agent: str = "") -> TokenPair:
    access, ttl = security.create_access_token(user.id, user.org_id, user.role)
    token, token_hash, expires = security.new_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=token_hash, expires_at=expires, user_agent=user_agent[:300]))
    return TokenPair(access_token=access, refresh_token=token, expires_in=ttl)


def challenge(user: User) -> TwoFactorChallenge:
    """The password was right; the account asks for a second factor (IDN-015)."""
    token, ttl = security.create_challenge(user.id, user.password_hash)
    return TwoFactorChallenge(challenge=token, expires_in=ttl)


def set_up_challenge(user: User) -> TwoFactorSetUpChallenge:
    """The password was right; the organisation requires two factors and the account has none yet: set them up first (IDN-018)."""
    token, ttl = security.create_challenge(user.id, user.password_hash, "2fa_setup")
    return TwoFactorSetUpChallenge(challenge=token, expires_in=ttl)


def second_step(user: User) -> TwoFactorChallenge | TwoFactorSetUpChallenge | None:
    """What a sign-in asks for after the password: a code (IDN-015), setting up the app as the organisation requires (IDN-018), or
    nothing more."""
    if user.two_factor:
        return challenge(user)
    if user.must_set_up_two_factor:
        return set_up_challenge(user)
    return None


def check_lock(user: User) -> None:
    now = utcnow()
    if user.locked_until and user.locked_until > now:
        minutes = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
        raise Locked(f"Too many failed attempts. Try again in {minutes} minute(s).")


def count_failure(db: Session, user: User) -> None:
    """A wrong password or code: counted against the account, which is locked for a while after too many."""
    s = get_settings()
    user.failed_logins += 1
    if user.failed_logins >= s.max_failed_logins:
        user.locked_until = utcnow() + timedelta(minutes=s.lockout_minutes)
        user.failed_logins = 0
    db.commit()  # the counter must survive the error response


def register(db: Session, data: RegisterIn, user_agent: str = "") -> TokenPair:
    if not get_settings().allow_self_registration:
        raise Forbidden("Self-registration is switched off. Ask your administrator for an account.")
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise Conflict("An account with this email already exists.")
    org = Organization(name=data.organization_name.strip(), kind=data.organization_kind)
    db.add(org)
    db.flush()
    user = User(org_id=org.id, email=email, full_name=data.full_name.strip(), role=Role.OWNER.value,
                password_hash=security.hash_password(data.password), last_login_at=utcnow())
    db.add(user)
    db.flush()
    audit(db, user, "organization.created", "organization", org.id, f"Organisation {org.name} registered")
    return _issue_tokens(db, user, user_agent)


def login(db: Session, email: str, password: str, user_agent: str = "") -> TokenPair | TwoFactorChallenge | TwoFactorSetUpChallenge:
    """Tokens; or, for an account with two-factor sign-in on, the challenge to send back with a code (IDN-015); or, where the
    organisation requires two factors and the account has none, the challenge to set them up (IDN-018). The failed attempts are
    cleared only when the sign-in is complete, so the right password does not reset the count of wrong codes."""
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        security.hash_password(password)  # spend the same time whether or not the account exists
        raise Unauthorized("Incorrect email or password.")
    check_lock(user)
    if not security.verify_password(password, user.password_hash):
        count_failure(db, user)
        raise Unauthorized("Incorrect email or password.")
    if not user.is_active:
        raise Forbidden("This account is deactivated.")
    if security.password_needs_rehash(user.password_hash):
        user.password_hash = security.hash_password(password)
    step = second_step(user)
    if step is not None:
        return step
    user.failed_logins, user.locked_until, user.last_login_at = 0, None, utcnow()
    return _issue_tokens(db, user, user_agent)


def refresh(db: Session, token: str, user_agent: str = "") -> TokenPair:
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == security.digest(token)))
    if row is None:
        raise Unauthorized("Session expired. Sign in again.")
    if row.revoked_at is not None:
        # A rotated token was presented again: assume it leaked and end every session of this user.
        db.execute(update(RefreshToken).where(RefreshToken.user_id == row.user_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))
        db.commit()
        raise Unauthorized("Session expired. Sign in again.")
    if row.expires_at <= utcnow():
        raise Unauthorized("Session expired. Sign in again.")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise Unauthorized("Session expired. Sign in again.")
    row.revoked_at = utcnow()
    return _issue_tokens(db, user, user_agent)


def logout(db: Session, token: str) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.token_hash == security.digest(token), RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))


def list_users(db: Session, org_id: uuid.UUID) -> list[User]:
    return list(db.scalars(select(User).where(User.org_id == org_id).order_by(User.full_name)))


def create_user(db: Session, actor: User, data: UserCreate) -> User:
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise Conflict("An account with this email already exists.")
    if data.role == Role.OWNER and actor.role != Role.OWNER.value:
        raise Forbidden("Only an owner can create another owner.")
    user = User(org_id=actor.org_id, email=email, full_name=data.full_name.strip(), designation=data.designation, role=data.role.value,
                password_hash=security.hash_password(data.password))
    db.add(user)
    db.flush()
    audit(db, actor, "user.created", "user", user.id, f"User {user.full_name} added as {user.role}")
    return user


def update_user(db: Session, actor: User, user_id: uuid.UUID, data: UserUpdate) -> User:
    user = db.get(User, user_id)
    if user is None or user.org_id != actor.org_id:
        raise NotFound("User not found.")
    changes = data.model_dump(exclude_unset=True)
    touches_owner = user.role == Role.OWNER.value or changes.get("role") == Role.OWNER
    if touches_owner and actor.role != Role.OWNER.value:
        raise Forbidden("Only an owner can change an owner account.")
    losing_owner = user.role == Role.OWNER.value and (changes.get("role", Role.OWNER) != Role.OWNER or changes.get("is_active") is False)
    if losing_owner:
        owners = db.scalar(select(func.count()).select_from(User).where(User.org_id == actor.org_id, User.role == Role.OWNER.value, User.is_active))
        if (owners or 0) <= 1:
            raise Conflict("The organisation must keep at least one active owner.")
    for key, value in changes.items():
        setattr(user, key, value.value if isinstance(value, Role) else value)
    if changes.get("is_active") is False:
        db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))
    audit(db, actor, "user.updated", "user", user.id, f"User {user.full_name} updated", {k: str(v) for k, v in changes.items()})
    return user


def change_password(db: Session, user: User, current: str, new: str) -> None:
    if not security.verify_password(current, user.password_hash):
        raise Unauthorized("Current password is incorrect.")
    user.password_hash = security.hash_password(new)
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))
    audit(db, user, "user.password_changed", "user", user.id, "Password changed")


def recent_audit(db: Session, org_id: uuid.UUID, limit: int = 50, visible: ColumnElement[bool] | None = None) -> list[AuditLog]:
    """The latest entries; ``visible`` leaves out those of projects the reader may not open (projects.access.audit_visible)."""
    stmt = select(AuditLog).where(AuditLog.org_id == org_id)
    if visible is not None:
        stmt = stmt.where(visible)
    return list(db.scalars(stmt.order_by(AuditLog.created_at.desc()).limit(limit)))


def get_organization(db: Session, org_id: uuid.UUID) -> Organization:
    org = db.get(Organization, org_id)
    if org is None:
        raise NotFound("Organisation not found.")
    return org


def end_sessions(db: Session, user_ids: list[uuid.UUID]) -> None:
    if user_ids:
        db.execute(update(RefreshToken).where(RefreshToken.user_id.in_(user_ids), RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))


def _two_factor_rule(db: Session, actor: User, org: Organization, on: bool) -> None:
    """Everyone signs in with two factors, or not (IDN-018). Turned on only by someone who has them on (it would sign them out too);
    the sessions of every member without them end, and each sets them up at the next sign-in, an invitation's included."""
    if on:
        if not actor.two_factor:
            raise Conflict("Turn on two-factor sign-in for your own account first (Your account): the rule applies to you too.")
        ids = list(db.scalars(select(User.id).where(User.org_id == org.id, User.is_active, User.totp_enabled_at.is_(None))))
        end_sessions(db, ids)
        org.require_two_factor = True
        audit(db, actor, "organization.two_factor_required", "organization", org.id,
              f"Everyone at {org.name} signs in with two factors; {len(ids)} member(s) set them up at their next sign-in", {"to_set_up": len(ids)})
    else:
        org.require_two_factor = False
        audit(db, actor, "organization.two_factor_not_required", "organization", org.id,
              f"Two-factor sign-in is each member's own choice again at {org.name}")


def update_organization(db: Session, actor: User, data: OrganizationUpdate) -> Organization:
    """Change the fields sent. The audit records each field that changed, as it was and as it is; the rule on two factors has its
    own entry (IDN-018)."""
    org = get_organization(db, actor.org_id)
    changes = data.model_dump(exclude_unset=True)
    if "require_two_factor" in changes:
        rule = changes.pop("require_two_factor")
        if rule is None:
            raise Invalid("Say whether everyone must sign in with two factors (true or false); leave it out to keep the rule as it is.")
        if rule != org.require_two_factor:
            _two_factor_rule(db, actor, org, rule)
    if "name" in changes and changes["name"] is None:
        raise Invalid("The organisation's name cannot be removed; leave it out to keep it.")
    if "kind" in changes and changes["kind"] is None:
        raise Invalid("The type of organisation cannot be removed; leave it out to keep it.")
    changes = {k: "" if v is None else v for k, v in changes.items()}
    changed = {k: v for k, v in changes.items() if v != getattr(org, k)}
    if not changed:
        return org
    was = {k: getattr(org, k) for k in changed}
    for key, value in changed.items():
        setattr(org, key, value)
    fields = ", ".join({"name": "name", "kind": "type", "address": "address", "contact": "contact details"}[k] for k in changed)
    audit(db, actor, "organization.updated", "organization", org.id, f"Organisation {org.name} updated: {fields}",
          {k: f"{was[k]} -> {v}".replace("\n", ", ")[:200] for k, v in changed.items()})
    return org


def set_logo(db: Session, actor: User, raw: bytes) -> Organization:
    """Store a new logo (normalised to PNG, see ``logo.py``)."""
    org = get_organization(db, actor.org_id)
    org.logo, org.logo_digest = normalise_logo(raw)
    audit(db, actor, "organization.logo_set", "organization", org.id, f"Logo of {org.name} replaced")
    return org


def remove_logo(db: Session, actor: User) -> Organization:
    org = get_organization(db, actor.org_id)
    if org.logo_digest is not None:
        org.logo, org.logo_digest = None, None
        audit(db, actor, "organization.logo_removed", "organization", org.id, f"Logo of {org.name} removed")
    return org


def logo_of(db: Session, org_id: uuid.UUID) -> tuple[bytes, str]:
    """The stored logo (PNG) and its digest; not found when there is none."""
    org = get_organization(db, org_id)
    if org.logo is None or org.logo_digest is None:
        raise NotFound("This organisation has no logo.")
    return org.logo, org.logo_digest


def letterhead(org: Organization) -> dict[str, Any]:
    """The organisation's part of a report's title block (PLAT-017): its name, address, contact line and logo (PNG or none)."""
    return {"organization": org.name, "address": org.address, "contact": org.contact, "logo": org.logo if org.logo_digest else None}
