"""Invitations and password resets (IDN-014, D50): one-time links that set a user's password.

* An administrator invites a person: the account is made without a password, and the invitation's link sets one.
* Anyone may ask for a link to reset their password by mail. The answer never says whether the email has an account, and the
  mail is sent after the answer, so its timing does not say either.
* An administrator may send any user of the organisation a reset link (or the invitation again); only an owner may for an owner.
* Where no mail server is configured, or the mail fails, the administrator is given the link to hand over. A person asking for
  their own reset is told to ask an administrator.

A link is 32 random bytes, kept as its SHA-256 digest; it is used once, and a newer link of the same purpose ends the older one.
It travels in the fragment of the address (``/set-password#token=...``), so no server or proxy log ever holds it.
"""

from __future__ import annotations

import logging
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Any, Literal

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import mail, security
from app.core.config import get_settings
from app.core.database import utcnow
from app.core.errors import Conflict, NotFound
from app.modules.identity import roles
from app.modules.identity.models import PasswordLink, RefreshToken, User
from app.modules.identity.permissions import CUSTOM
from app.modules.identity.schemas import InvitationIn, TokenPair, TwoFactorChallenge, TwoFactorSetUpChallenge
from app.modules.identity.service import _issue_tokens, audit, second_step

log = logging.getLogger("clp.mail")
Purpose = Literal["invitation", "reset"]
THROTTLE = timedelta(minutes=2)  # a person asking again within this gets no second mail
GONE = "This link has expired or has already been used. Ask for a new one."


def _lifetime(purpose: Purpose) -> timedelta:
    s = get_settings()
    return timedelta(days=s.invitation_days) if purpose == "invitation" else timedelta(minutes=s.reset_link_minutes)


def _new_link(db: Session, user: User, purpose: Purpose, created_by: uuid.UUID | None) -> tuple[str, datetime]:
    now = utcnow()
    db.execute(update(PasswordLink).where(PasswordLink.user_id == user.id, PasswordLink.purpose == purpose, PasswordLink.used_at.is_(None))
               .values(used_at=now))
    token = secrets.token_urlsafe(32)
    expires = now + _lifetime(purpose)
    db.add(PasswordLink(user_id=user.id, purpose=purpose, token_hash=security.digest(token), expires_at=expires, created_by=created_by))
    db.flush()
    return token, expires


def link_url(base: str, token: str) -> str:
    return f"{base.rstrip('/')}/set-password#token={token}"


def _when(t: datetime) -> str:
    return t.strftime("%d %b %Y, %H:%M UTC").lstrip("0")


def _mail(user: User, purpose: Purpose, url: str, expires: datetime, actor: User | None) -> mail.Mail:
    org = user.organization.name
    if purpose == "invitation":
        by = f"{actor.full_name} has invited you" if actor else "You are invited"
        return mail.Mail(user.email, f"You are invited to {org} on CivilLabPro OS", (
            f"{by} to {org} on CivilLabPro OS, as {user.role_label if user.role == CUSTOM else user.role_label.lower()}.\n\n"
            f"Choose your password and sign in:\n{url}\n\n"
            f"The link works once, until {_when(expires)}. Your account is {user.email}.\n"
            "If you were not expecting this, ignore this email.\n"))
    first = (f"{actor.full_name} sent you a link to set a new password for your account {user.email} at {org}." if actor
             else f"Someone, probably you, asked to reset the password of your account {user.email} at {org}.")
    return mail.Mail(user.email, "Reset your CivilLabPro OS password", (
        f"{first}\n\n"
        f"Choose a new password:\n{url}\n\n"
        f"The link works once, until {_when(expires)}.\n"
        "If you did not ask for it, ignore this email: your password stays as it is.\n"))


def _hand_over(message: mail.Mail, url: str, expires: datetime) -> dict[str, Any]:
    """Send the mail; where there is no mail server or it fails, return the link for the administrator to hand over instead."""
    m = mail.mailer()
    if m is not None:
        try:
            m.send(message)
            return {"sent": True, "link": None, "expires_at": expires, "reason": None}
        except mail.MailError:
            return {"sent": False, "link": url, "expires_at": expires, "reason": "The email could not be sent."}
    return {"sent": False, "link": url, "expires_at": expires, "reason": "No mail server is set up."}


def invite(db: Session, actor: User, data: InvitationIn, base: str) -> tuple[User, dict[str, Any]]:
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise Conflict("An account with this email already exists.")
    given = roles.resolve(db, actor, data.role)
    user = User(org_id=actor.org_id, email=email, full_name=data.full_name.strip(), designation=data.designation.strip(), password_hash="")
    given.apply(user)
    db.add(user)
    db.flush()
    db.refresh(user)  # its organisation, for the mail
    token, expires = _new_link(db, user, "invitation", actor.id)
    url = link_url(base, token)
    out = _hand_over(_mail(user, "invitation", url, expires, actor), url, expires)
    audit(db, actor, "user.invited", "user", user.id, f"{user.full_name} invited as {given.label}" + ("" if out["sent"] else ", the link handed over"))
    return user, out


def send_link(db: Session, actor: User, user_id: uuid.UUID, base: str) -> dict[str, Any]:
    """A new link for a user of the organisation: the invitation again if they have not joined, else a password reset."""
    user = db.get(User, user_id)
    if user is None or user.org_id != actor.org_id:
        raise NotFound("User not found.")
    roles.check_may_manage(actor, user, "send a password link")
    if not user.is_active:
        raise Conflict("This account is deactivated. Activate it first.")
    purpose: Purpose = "invitation" if user.invited else "reset"
    token, expires = _new_link(db, user, purpose, actor.id)
    url = link_url(base, token)
    out = _hand_over(_mail(user, purpose, url, expires, actor), url, expires)
    what = "Invitation sent again" if purpose == "invitation" else "Password reset link sent"
    audit(db, actor, f"user.{'invitation_resent' if purpose == 'invitation' else 'reset_link_sent'}", "user", user.id,
          f"{what} to {user.full_name}" + ("" if out["sent"] else ", the link handed over"))
    return out


def request_reset(db: Session, email: str, base: str) -> mail.Mail | None:
    """A person asks for a reset link. Returns the mail to send (after the answer), or None: no such active account, or a link
    was sent moments ago. The caller answers the same either way."""
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None or not user.is_active:
        return None
    recent = db.scalar(select(PasswordLink.id).where(PasswordLink.user_id == user.id, PasswordLink.purpose == "reset",
                                                     PasswordLink.created_at > utcnow() - THROTTLE))
    if recent is not None:
        return None
    token, expires = _new_link(db, user, "reset", None)
    audit(db, user, "user.reset_requested", "user", user.id, f"{user.full_name} asked for a password reset link")
    return _mail(user, "reset", link_url(base, token), expires, None)


def send_quietly(message: mail.Mail) -> None:
    """Send a mail after the answer has gone; a failure is logged (without the address), never shown."""
    m = mail.mailer()
    if m is None:
        return
    try:
        m.send(message)
    except mail.MailError:
        pass  # logged by the mailer


def _live(db: Session, token: str) -> tuple[PasswordLink, User]:
    # a single sign-on's ticket (IDN-013) is kept in the same table and is never a link that sets a password
    link = db.scalar(select(PasswordLink).where(PasswordLink.token_hash == security.digest(token), PasswordLink.purpose.in_(("invitation", "reset"))))
    if link is None or link.used_at is not None or link.expires_at <= utcnow():
        raise NotFound(GONE)
    user = db.get(User, link.user_id)
    if user is None or not user.is_active:
        raise NotFound(GONE)
    return link, user


def check(db: Session, token: str) -> dict[str, Any]:
    """What a link is for, to show on the page before the password is chosen."""
    link, user = _live(db, token)
    return {"purpose": link.purpose, "email": user.email, "full_name": user.full_name, "organization": user.organization.name,
            "expires_at": link.expires_at}


def use(db: Session, token: str, password: str, user_agent: str = "") -> TokenPair | TwoFactorChallenge | TwoFactorSetUpChallenge:
    """Set the password, end every other link and every session of the user, and sign them in; for an account with two-factor
    sign-in on, the new password is set and the challenge given, to be completed with a code (IDN-015): a reset link is no way
    round the second factor. Its count of failed attempts is then left as it was. Where the organisation requires two factors and
    the account has none, an invitation's included, the challenge to set them up is given (IDN-018)."""
    link, user = _live(db, token)
    now = utcnow()
    joined = user.invited
    user.password_hash = security.hash_password(password)
    step = second_step(user)
    if step is None:
        user.failed_logins, user.locked_until, user.last_login_at = 0, None, now
    db.execute(update(PasswordLink).where(PasswordLink.user_id == user.id, PasswordLink.used_at.is_(None)).values(used_at=now))
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)).values(revoked_at=now))
    if joined:
        audit(db, user, "user.joined", "user", user.id, f"{user.full_name} accepted the invitation")
    else:
        audit(db, user, "user.password_reset", "user", user.id, f"{user.full_name} set a new password from a reset link")
    return step if step is not None else _issue_tokens(db, user, user_agent)
