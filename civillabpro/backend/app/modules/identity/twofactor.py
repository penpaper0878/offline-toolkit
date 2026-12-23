"""Two-factor sign-in with an authenticator app (IDN-015): setting it up, the second step of signing in, recovery codes,
turning it off, and an administrator's reset for someone who has lost their device and their codes.

The codes are RFC 6238's (``app/core/totp.py``). A wrong code counts against the account as a wrong password does, so the
lockout that stops password guessing stops code guessing too; and the address's sign-in limit (IDN-016) counts both.
Setting it up, renewing the recovery codes and turning it off each ask for the password again, so a session left open is not
enough to change how the account signs in.

Where the organisation requires two factors (IDN-018), a member without them sets them up at sign-in, after the password: the
key from ``begin_at_sign_in``, a code from the app to ``finish_at_sign_in``, which turns it on, gives the recovery codes and signs
in. Turning it off under the rule ends every session of the person, so the next sign-in sets it up again (on a new phone, say).
"""

from __future__ import annotations

import time
import uuid

import jwt
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core import security, totp
from app.core.database import utcnow
from app.core.errors import Conflict, Forbidden, Invalid, NotFound, Unauthorized
from app.modules.identity import qr
from app.modules.identity.models import RefreshToken, User
from app.modules.identity.permissions import Role
from app.modules.identity.schemas import SetUpSignInOut, TokenPair
from app.modules.identity.service import _issue_tokens, audit, check_lock, count_failure, end_sessions

ISSUER = "CivilLabPro"  # the name the authenticator app shows above the code

clock = time.time  # Unix seconds; the tests move it


class SignInExpired(Unauthorized):
    code = "sign_in_expired"


def _wrong(field: str, message: str) -> Invalid:
    return Invalid(message, [{"field": field, "message": message}])


def _confirm_password(db: Session, user: User, password: str) -> None:
    check_lock(user)
    if not security.verify_password(password, user.password_hash):
        count_failure(db, user)
        raise _wrong("password", "Your password is not right.")


def _use_code(db: Session, user: User, code: str) -> str | None:
    """Spend a code: "totp" for the app's code (its step then used), "recovery" for a recovery code (then gone); none if it is
    neither. A step is marked used by a conditional update, so two requests with one code cannot both succeed."""
    if not user.totp_secret:
        return None
    if totp.looks_like_recovery(code):
        d = totp.recovery_digest(code)
        left = list(user.totp_recovery or [])
        if d not in left:
            return None
        left.remove(d)
        user.totp_recovery = left
        return "recovery"
    step = totp.match(user.totp_secret, code, clock(), user.totp_last_step)
    if step is None:
        return None
    done = db.execute(update(User).where(User.id == user.id, User.totp_last_step < step).values(totp_last_step=step)
                      .execution_options(synchronize_session="fetch"))
    return "totp" if done.rowcount else None  # type: ignore[attr-defined]


def complete_sign_in(db: Session, challenge: str, code: str, user_agent: str = "") -> TokenPair:
    """The second step: the challenge from the password step and a code. A wrong code counts as a failed sign-in."""
    expired = SignInExpired("This sign-in has expired. Enter your email and password again.")
    try:
        payload = security.decode_challenge(challenge)
        user = db.get(User, uuid.UUID(payload["sub"]))
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise expired from exc
    if user is None or not user.is_active or not user.two_factor or payload["pwd"] != security.digest(user.password_hash)[:16]:
        raise expired
    check_lock(user)
    used = _use_code(db, user, code)
    if used is None:
        count_failure(db, user)
        raise Unauthorized("That code is not right. Enter the code your app shows now, or a recovery code.")
    user.failed_logins, user.locked_until, user.last_login_at = 0, None, utcnow()
    if used == "recovery":
        left = len(user.totp_recovery)
        audit(db, user, "user.recovery_code_used", "user", user.id, f"{user.full_name} signed in with a recovery code; {left} left")
    return _issue_tokens(db, user, user_agent)


def _new_key(user: User) -> dict[str, str]:
    user.totp_secret = totp.new_secret()
    uri = totp.provisioning_uri(user.totp_secret, user.email, ISSUER)
    return {"secret": user.totp_secret, "uri": uri, "qr_svg": qr.svg(uri)}


def set_up(db: Session, user: User, password: str) -> dict[str, str]:
    """A new key for the app, kept on the account but not in use until a code from it is entered (``turn_on``)."""
    if user.two_factor:
        raise Conflict("Two-factor sign-in is already on. Turn it off first to move it to another device.")
    _confirm_password(db, user, password)
    return _new_key(user)


def _new_codes(user: User) -> list[str]:
    codes = totp.new_recovery_codes()
    user.totp_recovery = [totp.recovery_digest(c) for c in codes]
    return codes


def turn_on(db: Session, user: User, code: str) -> list[str]:
    """A code from the app proves it holds the key: two-factor sign-in is on. Returns the recovery codes, shown once."""
    if user.two_factor:
        raise Conflict("Two-factor sign-in is already on.")
    if not user.totp_secret:
        raise Conflict("Start the set-up first: it gives the key for the app.")
    return _enable(db, user, code, f"{user.full_name} turned on two-factor sign-in")


def _enable(db: Session, user: User, code: str, summary: str) -> list[str]:
    assert user.totp_secret is not None
    step = totp.match(user.totp_secret, code, clock())
    if step is None:
        raise _wrong("code", "That code is not right. Check that the phone's clock is set automatically, and enter the code shown now.")
    user.totp_enabled_at, user.totp_last_step = utcnow(), step
    codes = _new_codes(user)
    audit(db, user, "user.two_factor_on", "user", user.id, summary)
    return codes


def _setting_up(db: Session, challenge: str) -> User:
    """The member a set-up challenge names, while the organisation still requires two factors and they have none (IDN-018)."""
    expired = SignInExpired("This sign-in has expired. Enter your email and password again.")
    try:
        payload = security.decode_challenge(challenge, "2fa_setup")
        user = db.get(User, uuid.UUID(payload["sub"]))
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise expired from exc
    if user is None or not user.is_active or payload["pwd"] != security.digest(user.password_hash)[:16]:
        raise expired
    if not user.must_set_up_two_factor:  # set up in the meantime, or the rule lifted: start again, and sign in as the account now asks
        raise expired
    check_lock(user)
    return user


def begin_at_sign_in(db: Session, challenge: str) -> dict[str, str]:
    """A key for the app, at a sign-in the organisation's rule asks it of; asking again gives a new key and ends the old."""
    return _new_key(_setting_up(db, challenge))


def finish_at_sign_in(db: Session, challenge: str, code: str, user_agent: str = "") -> SetUpSignInOut:
    """A code from the app: two-factor sign-in is on, the recovery codes are given (shown once), and the person is signed in. A
    wrong code is not counted against the account: the one who holds the challenge has just been shown the key."""
    user = _setting_up(db, challenge)
    if not user.totp_secret:
        raise Conflict("Start the set-up first: it gives the key for the app.")
    codes = _enable(db, user, code, f"{user.full_name} set up two-factor sign-in at sign-in, as the organisation requires")
    user.failed_logins, user.locked_until, user.last_login_at = 0, None, utcnow()
    return SetUpSignInOut(**_issue_tokens(db, user, user_agent).model_dump(), codes=codes)


def renew_codes(db: Session, user: User, password: str) -> list[str]:
    """New recovery codes; the old ones stop working."""
    if not user.two_factor:
        raise Conflict("Two-factor sign-in is not on.")
    _confirm_password(db, user, password)
    codes = _new_codes(user)
    audit(db, user, "user.recovery_codes_renewed", "user", user.id, f"{user.full_name} made new recovery codes")
    return codes


def _clear(user: User) -> None:
    user.totp_secret, user.totp_enabled_at, user.totp_last_step, user.totp_recovery = None, None, 0, []


def turn_off(db: Session, user: User, password: str, code: str) -> None:
    """Off, with the password and a code (or a recovery code): someone with the session and the password but not the phone
    cannot take the second factor away."""
    if not user.two_factor:
        raise Conflict("Two-factor sign-in is not on.")
    _confirm_password(db, user, password)
    if _use_code(db, user, code) is None:
        count_failure(db, user)
        raise _wrong("code", "That code is not right. Enter the code your app shows now, or a recovery code.")
    _clear(user)
    if user.organization.require_two_factor:  # the rule holds: no session without a second factor; the next sign-in sets it up again
        end_sessions(db, [user.id])
        audit(db, user, "user.two_factor_off", "user", user.id, f"{user.full_name} turned off two-factor sign-in; signed out, to set it up again "
              "at the next sign-in, as the organisation requires")
        return
    audit(db, user, "user.two_factor_off", "user", user.id, f"{user.full_name} turned off two-factor sign-in")


def reset(db: Session, actor: User, user_id: uuid.UUID) -> User:
    """An administrator turns off another person's two-factor sign-in, for one who has lost the device and the recovery codes.
    Their sessions end; they sign in with the password and may set it up again."""
    user = db.get(User, user_id)
    if user is None or user.org_id != actor.org_id:
        raise NotFound("User not found.")
    if user.id == actor.id:
        raise Conflict("Turn your own two-factor sign-in off on your account page: it asks for your password and a code.")
    if user.role == Role.OWNER.value and actor.role != Role.OWNER.value:
        raise Forbidden("Only an owner can reset an owner's two-factor sign-in.")
    if not user.two_factor:
        raise Conflict(f"{user.full_name} does not have two-factor sign-in on.")
    _clear(user)
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))
    audit(db, actor, "user.two_factor_reset", "user", user.id, f"Two-factor sign-in of {user.full_name} reset")
    return user
