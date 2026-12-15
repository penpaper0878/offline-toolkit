"""Runtime settings, read from environment variables prefixed ``CLP_`` (or a .env file)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_SECRET = "development-only-secret-change-me-0000000000"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CLP_", env_file=".env", extra="ignore")

    env: Literal["development", "test", "production"] = "development"
    # PostgreSQL (+ PostGIS) on servers; SQLite is the offline / desktop store.
    database_url: str = "sqlite:///./civillabpro.db"
    jwt_secret: str = _DEV_SECRET
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 14
    allow_self_registration: bool = True
    allow_self_approval: bool = False  # four-eyes rule: a design is approved by someone other than its designer
    max_failed_logins: int = 5
    lockout_minutes: int = 15
    # Per-address limits on the sign-in endpoints (IDN-016, app/core/ratelimit.py), counted in this process over a window.
    auth_rate_limits: bool = True
    auth_rate_window_minutes: int = 15
    auth_failures_per_address: int = 20  # failed logins and link uses
    auth_resets_per_address: int = 5  # "Forgot your password?" requests
    auth_registrations_per_address: int = 10
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    # Built web client (frontend/dist). When set, this process also serves the UI: one process for
    # a desktop install or a small server. Leave unset when a web server or CDN serves the client.
    static_dir: Path | None = None
    # The log (stderr): one line per request and per error. JSON for a log collector, text for a file a person reads (the
    # desktop's). Unset: JSON in production, text otherwise.
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["json", "text"] | None = None
    # GET /api/v1/metrics (Prometheus text) answers only when this is set, and only to "Authorization: Bearer <token>".
    metrics_token: str | None = None
    # Outgoing mail (IDN-014): invitations and password resets. Without a host nothing is mailed: an administrator is shown the
    # link to hand over, and "Forgot your password?" says to ask one (the desktop app's case).
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_security: Literal["starttls", "ssl", "none"] = "starttls"
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None  # "CivilLabPro OS <noreply@example.com>"
    # The address people open the application at, for the links in mail ("https://clp.example.com"); unset, the address the
    # request came to (right behind a proxy that passes the host and scheme).
    public_url: str | None = None
    reset_link_minutes: int = 60
    invitation_days: int = 7
    # File storage (PLAT-012, app/core/storage.py): a folder on this machine, or an S3-compatible object store. The folder defaults
    # to one beside a SQLite database file ("civillabpro.db" keeps "civillabpro-files"), else "./files".
    storage: Literal["local", "s3"] = "local"
    storage_dir: Path | None = None
    s3_endpoint: str | None = None  # "https://s3.ap-south-1.amazonaws.com", "http://minio:9000"
    s3_bucket: str | None = None
    s3_region: str = "us-east-1"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_prefix: str = ""  # keys are stored under it ("civillabpro/<organisation>/<file>")
    file_max_mb: int = 25  # the largest file one upload may carry

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper(cls, v: object) -> object:
        return v.upper() if isinstance(v, str) else v

    @field_validator("metrics_token", mode="before")
    @classmethod
    def _token(cls, v: object) -> object:
        if isinstance(v, str) and not v.strip():
            return None
        if isinstance(v, str) and len(v) < 32:
            raise ValueError("CLP_METRICS_TOKEN must be a random value of at least 32 characters.")
        return v

    @field_validator("smtp_host", "smtp_username", "smtp_password", "smtp_from", "public_url", "s3_endpoint", "s3_bucket", "s3_access_key",
                     "s3_secret_key", "storage_dir", mode="before")
    @classmethod
    def _blank(cls, v: object) -> object:
        return None if isinstance(v, str) and not v.strip() else v

    @field_validator("public_url")
    @classmethod
    def _public_url(cls, v: str | None) -> str | None:
        if v is not None and not v.startswith(("http://", "https://")):
            raise ValueError("CLP_PUBLIC_URL must start with http:// or https://.")
        return None if v is None else v.rstrip("/")

    @property
    def mail_enabled(self) -> bool:
        return self.smtp_host is not None

    @property
    def log_style(self) -> Literal["json", "text"]:
        return self.log_format or ("json" if self.env == "production" else "text")

    @model_validator(mode="after")
    def _production_is_configured(self) -> Settings:
        if self.smtp_host and not self.smtp_from:
            raise ValueError("CLP_SMTP_FROM must be set with CLP_SMTP_HOST: the address mail is sent from.")
        if self.storage == "s3":
            missing = [f"CLP_S3_{n.upper()}" for n in ("endpoint", "bucket", "access_key", "secret_key") if not getattr(self, f"s3_{n}")]
            if missing:
                raise ValueError(f"CLP_STORAGE=s3 needs {', '.join(missing)}.")
            if not (self.s3_endpoint or "").startswith(("http://", "https://")):
                raise ValueError("CLP_S3_ENDPOINT must start with http:// or https://.")
        if self.file_max_mb < 1:
            raise ValueError("CLP_FILE_MAX_MB must be at least 1.")
        if self.env == "production":
            if self.jwt_secret == _DEV_SECRET or len(self.jwt_secret) < 32:
                raise ValueError("CLP_JWT_SECRET must be set to a random value of at least 32 characters in production.")
            if self.database_url.startswith("sqlite") and "CLP_ALLOW_SQLITE" not in __import__("os").environ:
                raise ValueError("Production expects PostgreSQL. Set CLP_DATABASE_URL, or CLP_ALLOW_SQLITE=1 for a single-user desktop install.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
