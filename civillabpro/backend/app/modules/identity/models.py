"""Identity and access: organisations (tenants), their own roles, users, refresh tokens, password links and the audit trail."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, LargeBinary, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, IdMixin, JSONDoc, TimestampMixin, UTCDateTime, utcnow
from app.modules.identity.permissions import role_key, role_label


class Organization(IdMixin, TimestampMixin, Base):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(40), default="consultant")  # consultant, contractor, government, laboratory, academic
    # The letterhead on every report (PLAT-017): the postal address (up to four lines), a contact line and the logo.
    address: Mapped[str] = mapped_column(String(400), default="")
    contact: Mapped[str] = mapped_column(String(200), default="")
    # A PNG, normalised on upload; deferred, so loading the signed-in user does not load it.
    logo: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)
    logo_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)  # SHA-256 of the logo: there is one, and which
    # IDN-018: everyone signs in with two factors; a member without them sets them up at their next sign-in
    require_two_factor: Mapped[bool] = mapped_column(Boolean, default=False)


class CustomRole(IdMixin, TimestampMixin, Base):
    """One of an organisation's own roles (IDN-011): a name and a set of permissions, given to users beside the system roles."""

    __tablename__ = "roles"
    __table_args__ = (UniqueConstraint("org_id", "name"),)

    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(300), default="")
    permissions: Mapped[list[str]] = mapped_column(JSONDoc, default=list)  # closed, in the catalogue's order (domain/roles.py)


class SsoConfig(IdMixin, TimestampMixin, Base):
    """The organisation's OpenID Connect provider for single sign-on (IDN-013): one per organisation, set by its owner."""

    __tablename__ = "sso_configs"

    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), unique=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    provider_name: Mapped[str] = mapped_column(String(80), default="")  # on the sign-in button: "Continue with <name>"
    issuer: Mapped[str] = mapped_column(String(300))
    client_id: Mapped[str] = mapped_column(String(300))
    client_secret: Mapped[str] = mapped_column(String(500), default="")  # never returned by the API; empty for a public client (PKCE alone)
    domains: Mapped[list[str]] = mapped_column(JSONDoc, default=list)  # the organisation's email domains, lower case
    create_accounts: Mapped[bool] = mapped_column(Boolean, default=False)  # a person at a domain with no account gets one
    default_role: Mapped[str] = mapped_column(String(40), default="viewer")  # their role: a system code or a custom role's id


class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "users"

    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(200))
    designation: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))  # a system role's code, or "custom" with custom_role_id (permissions.py)
    # IDN-011: the organisation's own role, when role is "custom"; a role held by anyone is not deleted (identity.roles)
    custom_role_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("roles.id"), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    # Two-factor sign-in (IDN-015): the authenticator's key (base32; set while being set up, kept once on), when it was turned on,
    # the last time step whose code was used (a code is not accepted twice), and the digests of the unused recovery codes.
    totp_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    totp_enabled_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    totp_last_step: Mapped[int] = mapped_column(BigInteger, default=0)
    totp_recovery: Mapped[list[str]] = mapped_column(JSONDoc, default=list)
    # IDN-013: the provider's issuer and subject ("<iss> <sub>") once the person has signed in with single sign-on
    sso_subject: Mapped[str | None] = mapped_column(String(400), nullable=True, unique=True)

    organization: Mapped[Organization] = relationship(lazy="joined")
    custom_role: Mapped[CustomRole | None] = relationship(lazy="joined")

    @property
    def role_key(self) -> str:
        """The role as the client names it: a system role's code, or the id of the organisation's role (IDN-011)."""
        return role_key(self)

    @property
    def role_label(self) -> str:
        return role_label(self)

    @property
    def two_factor(self) -> bool:
        """Signing in asks for a code from an authenticator app as well as the password (IDN-015)."""
        return self.totp_enabled_at is not None

    @property
    def recovery_codes_left(self) -> int:
        return len(self.totp_recovery or []) if self.two_factor else 0

    @property
    def must_set_up_two_factor(self) -> bool:
        """The organisation requires two factors and this person has not set them up: signing in sets them up first (IDN-018)."""
        return self.organization.require_two_factor and not self.two_factor

    @property
    def invited(self) -> bool:
        """Invited and not yet joined: no password is set until the invitation's link is used (IDN-014), and they have not signed
        in with single sign-on (IDN-013), which joins them without one."""
        return not self.password_hash and self.sso_subject is None

    @property
    def single_sign_on(self) -> bool:
        """Has signed in through the organisation's provider (IDN-013)."""
        return self.sso_subject is not None


class RefreshToken(IdMixin, Base):
    __tablename__ = "refresh_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    user_agent: Mapped[str] = mapped_column(String(300), default="")


class PasswordLink(IdMixin, Base):
    """A link that sets a user's password once (IDN-014): an invitation to a new account, or a password reset. Only its digest
    is kept, as for refresh tokens. A new link of the same purpose ends the user's earlier one; using any link ends them all."""

    __tablename__ = "password_links"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(20))  # invitation | reset | sso (a single sign-on's ticket of two minutes, IDN-013)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)  # used, or ended by a newer link
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class AuditLog(IdMixin, Base):
    """Append-only record of who changed what. Never updated or deleted by the application."""

    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_log_org_created", "org_id", "created_at"),)

    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("organizations.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_name: Mapped[str] = mapped_column(String(200), default="")
    action: Mapped[str] = mapped_column(String(60))  # e.g. design.created
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    # The project the change belongs to, so that a restricted project's entries are shown only to those who may open it.
    # No foreign key: the record outlives a deleted project.
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    summary: Mapped[str] = mapped_column(String(300), default="")
    detail: Mapped[dict[str, Any]] = mapped_column(JSONDoc, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
