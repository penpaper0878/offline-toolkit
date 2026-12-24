from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, field_validator

OrgKind = Literal["consultant", "contractor", "government", "laboratory", "academic"]


def _strong(password: str) -> str:
    if not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password)):
        raise ValueError("Use at least one letter and one digit.")
    return password


class RegisterIn(BaseModel):
    organization_name: str = Field(min_length=2, max_length=200)
    organization_kind: OrgKind = "consultant"
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)

    _pw = field_validator("password")(_strong)


class TokenPair(BaseModel):
    """``refresh_token`` is null when it was set as a cookie instead (IDN-012)."""

    access_token: str
    refresh_token: str | None
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=200)


class TwoFactorChallenge(BaseModel):
    """The password was right and the account has two-factor sign-in on (IDN-015): send the challenge back to
    ``/auth/login/two-factor`` with a code within ``expires_in`` seconds. Answered with status 202 in place of the tokens."""

    two_factor_required: Literal[True] = True
    challenge: str
    expires_in: int


class TwoFactorSetUpChallenge(BaseModel):
    """The password was right; the organisation requires two-factor sign-in and this account has not set it up (IDN-018). Send the
    challenge to ``/auth/login/two-factor/setup`` for a key, then to ``/auth/login/two-factor/enable`` with a code from the app,
    within ``expires_in`` seconds. Answered with status 202 in place of the tokens."""

    two_factor_setup_required: Literal[True] = True
    challenge: str
    expires_in: int


class ChallengeIn(BaseModel):
    challenge: str = Field(min_length=20, max_length=2000)


class TwoFactorLoginIn(BaseModel):
    challenge: str = Field(min_length=20, max_length=2000)
    code: str = Field(min_length=1, max_length=40, description="The 6-digit code from the authenticator app, or a recovery code")


class PasswordConfirm(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class TwoFactorSetupOut(BaseModel):
    secret: str = Field(description="The key in base32, to type into an app that cannot read the QR code")
    uri: str = Field(description="The otpauth:// address the QR code holds")
    qr_svg: str = Field(description="The QR code as an SVG image")


class TwoFactorCodeIn(BaseModel):
    code: str = Field(min_length=1, max_length=40)


class TwoFactorOffIn(PasswordConfirm):
    code: str = Field(min_length=1, max_length=40, description="A code from the authenticator app, or a recovery code")


class RecoveryCodesOut(BaseModel):
    codes: list[str] = Field(description="Shown once: each signs in once in place of a code")


class SetUpSignInOut(TokenPair):
    """Two-factor sign-in set up at sign-in (IDN-018): the tokens, and the recovery codes, shown once."""

    codes: list[str] = Field(description="Shown once: each signs in once in place of a code")


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    kind: str
    address: str
    contact: str
    logo_digest: str | None = Field(description="SHA-256 of the logo, or none: whether there is one, and which (to cache it)")
    require_two_factor: bool = Field(False, description="Everyone signs in with two factors; a member without them sets them up at their next sign-in (IDN-018)")
    created_at: datetime
    updated_at: datetime


ADDRESS_LINES = 4


class OrganizationUpdate(BaseModel):
    """The organisation's details and letterhead (PLAT-017). Only the fields sent change; the name cannot be removed."""

    name: str | None = Field(None, min_length=2, max_length=200)
    kind: OrgKind | None = None
    address: str | None = Field(None, max_length=400, description=f"Postal address, up to {ADDRESS_LINES} lines")
    contact: str | None = Field(None, max_length=200, description="Telephone, email, website: one line")
    require_two_factor: bool | None = Field(None, description="Everyone signs in with two factors (IDN-018). Turned on only by someone who has "
                                                             "them on; the sessions of members without them end, and each sets them up at the next sign-in")

    @field_validator("name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        if v is not None and len(v.strip()) < 2:
            raise ValueError("Enter the organisation's name.")
        return None if v is None else v.strip()

    @field_validator("address")
    @classmethod
    def _address(cls, v: str | None) -> str | None:
        if v is None:
            return None
        lines = [line.strip() for line in v.replace("\r\n", "\n").split("\n")]
        lines = [line for line in lines if line]
        if len(lines) > ADDRESS_LINES:
            raise ValueError(f"Keep the address to {ADDRESS_LINES} lines; it has {len(lines)}.")
        return "\n".join(lines)

    @field_validator("contact")
    @classmethod
    def _contact(cls, v: str | None) -> str | None:
        if v is not None and ("\n" in v or "\r" in v):
            raise ValueError("Keep the contact details on one line.")
        return None if v is None else v.strip()


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: EmailStr
    full_name: str
    designation: str
    role: str = Field(validation_alias=AliasChoices("role_key", "role"),
                      description="A system role's code, or the id of one of the organisation's own roles (IDN-011)")
    role_label: str = ""
    is_active: bool
    invited: bool = Field(False, description="Invited and not yet joined: no password is set until the invitation is accepted")
    two_factor: bool = Field(False, description="Signing in asks for a code from an authenticator app as well (IDN-015)")
    single_sign_on: bool = Field(False, description="Has signed in through the organisation's provider (IDN-013)")
    last_login_at: datetime | None
    created_at: datetime


class MeOut(UserOut):
    organization: OrganizationOut
    permissions: list[str]
    recovery_codes_left: int = 0
    two_factor_since: datetime | None = None


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    designation: str = Field("", max_length=120)
    role: str = Field("engineer", max_length=40, description="A system role's code, or the id of one of the organisation's own roles")
    password: str = Field(min_length=10, max_length=128)

    _pw = field_validator("password")(_strong)


class InvitationIn(BaseModel):
    """A person to invite (IDN-014): the account is made without a password, which the invitation's link sets."""

    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    designation: str = Field("", max_length=120)
    role: str = Field("engineer", max_length=40, description="A system role's code, or the id of one of the organisation's own roles")


class LinkOut(BaseModel):
    """How a link reached its user: mailed (``sent``), or ``link`` to hand over, with the ``reason`` it was not mailed."""

    sent: bool
    link: str | None
    expires_at: datetime
    reason: str | None


class InvitationOut(LinkOut):
    user: UserOut


class ResetRequestIn(BaseModel):
    email: EmailStr


class LinkTokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class LinkInfoOut(BaseModel):
    purpose: Literal["invitation", "reset"]
    email: EmailStr
    full_name: str
    organization: str
    expires_at: datetime


class PasswordSetIn(LinkTokenIn):
    password: str = Field(min_length=10, max_length=128)

    _pw = field_validator("password")(_strong)


class AuthOptions(BaseModel):
    """What the sign-in page may offer: signing up, a reset link by mail, and single sign-on (some organisation has it on)."""

    self_registration: bool
    password_reset_by_mail: bool
    single_sign_on: bool = False


class UserUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=200)
    designation: str | None = Field(None, max_length=120)
    role: str | None = Field(None, max_length=40)
    is_active: bool | None = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10, max_length=128)

    _pw = field_validator("new_password")(_strong)


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    user_name: str
    action: str
    entity_type: str
    entity_id: uuid.UUID | None
    summary: str
    created_at: datetime


class RoleIn(BaseModel):
    """One of the organisation's own roles (IDN-011): a name, what it is for, and its permissions (those they need are added)."""

    name: str = Field(min_length=2, max_length=80)
    description: str = Field("", max_length=300)
    permissions: list[str] = Field(max_length=60)


class RoleUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=80)
    description: str | None = Field(None, max_length=300)
    permissions: list[str] | None = Field(None, max_length=60)


class RoleOut(BaseModel):
    """A role as the users page shows it: ``role`` is the key a user is given (a system code, or the custom role's id)."""

    role: str
    id: uuid.UUID | None
    label: str
    description: str
    permissions: list[str]
    system: bool
    holders: int
    assignable: bool
    editable: bool


class PermissionOut(BaseModel):
    code: str
    label: str
    group: str
    description: str
    implies: list[str]
    grantable: bool


class SsoIn(BaseModel):
    """The organisation's OpenID Connect provider (IDN-013). ``client_secret`` None keeps the one saved; an empty one clears it."""

    enabled: bool = False
    provider_name: str = Field("", max_length=80)
    issuer: str = Field(max_length=300)
    client_id: str = Field(max_length=300)
    client_secret: str | None = Field(None, max_length=500)
    domains: list[str] = Field(max_length=40)
    create_accounts: bool = False
    default_role: str = Field("viewer", max_length=40)


class SsoOut(BaseModel):
    """The settings as the owner sees them: never the client secret, only whether one is saved; the address to register at the
    provider as the redirect URI."""

    redirect_uri: str
    enabled: bool
    provider_name: str
    issuer: str
    client_id: str
    client_secret_set: bool
    domains: list[str]
    create_accounts: bool
    default_role: str
    updated_at: datetime | None


class SsoTestIn(BaseModel):
    issuer: str = Field(max_length=300)


class SsoTestOut(BaseModel):
    issuer: str
    authorization_endpoint: str
    token_endpoint: str
    jwks_uri: str
    signing_keys: int
    pkce: bool


class SsoStartIn(BaseModel):
    email: EmailStr


class SsoStartOut(BaseModel):
    url: str
    provider_name: str


class SsoFinishIn(BaseModel):
    ticket: str = Field(min_length=20, max_length=200)
