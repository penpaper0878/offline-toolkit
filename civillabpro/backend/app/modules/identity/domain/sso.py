"""Single sign-on with an OpenID Connect provider (IDN-013): the rules, without the framework or the network.

An organisation names its provider (Microsoft Entra ID, Google Workspace, Keycloak, Okta, a government directory): the issuer's
address, the client registered there, and the email domains that are the organisation's own. A person whose email is at one of
those domains signs in at the provider; the provider sends back an ID token, and these rules decide whether it signs anyone in:

* **The token is for this sign-in** (OpenID Connect Core 1.0, section 3.1.3.7): issued by the issuer named (``iss`` equal), for
  this client (``aud`` holds it; with more than one audience, ``azp`` is this client), not expired, not issued in the future, and
  carrying the nonce this sign-in sent. A clock difference of two minutes is allowed either way.
* **The email is the organisation's**: present, at one of its domains, and not marked unverified by the provider
  (``email_verified`` false). A provider that does not send ``email_verified`` (Microsoft Entra ID does not) is taken at its word
  for the organisation's own domains, which only it signs in.
* **The person is known by the provider's subject** (``iss`` and ``sub``) after their first sign-in, so an email given to someone
  else later at the provider does not open the first person's account.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

LEEWAY_S = 120
MAX_DOMAINS = 20

# Domains anyone can have an address at: never an organisation's own, so never one whose addresses single sign-on opens.
PUBLIC_DOMAINS = frozenset({
    "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "msn.com", "yahoo.com", "yahoo.co.in", "ymail.com",
    "rediffmail.com", "icloud.com", "me.com", "aol.com", "proton.me", "protonmail.com", "zoho.com", "zohomail.in", "gmx.com",
    "mail.com", "yandex.com",
})
DOMAIN = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
LOOPBACK = frozenset({"localhost", "127.0.0.1", "::1"})

# Why a sign-in came back to the sign-in page, by code: the code travels in the address, the words are the client's.
ERRORS = {
    "cancelled": "The sign-in at the provider was cancelled or refused.",
    "expired": "The sign-in took too long or was started in another browser. Start again.",
    "provider": "The provider could not be reached, or answered in a way CivilLabPro does not accept. Ask your administrator.",
    "token": "The provider's answer did not prove who you are. Ask your administrator.",
    "email": "The provider gave no email address at your organisation's domains.",
    "unverified": "The provider says your email address is not verified.",
    "no_account": "There is no account for you here. Ask your organisation's administrator to invite you.",
    "deactivated": "Your account is deactivated.",
    "other_identity": "Your account here is linked to another sign-in at the provider. Ask your administrator.",
    "off": "Single sign-on is turned off for your organisation. Sign in with your password.",
}


def clean_domains(raw: list[str]) -> list[str]:
    seen: list[str] = []
    for d in raw:
        d = d.strip().lower().lstrip("@").rstrip(".")
        if d and d not in seen:
            seen.append(d)
    return seen


def issuer_problem(issuer: str, loopback_http: bool = False) -> str | None:
    """The issuer is an https address with no query or fragment. Plain http only on this machine and only where the server allows it
    (not in production), for trying a provider out."""
    parts = urlsplit(issuer.strip())
    if parts.scheme not in ("https", "http") or not parts.hostname:
        return "Give the issuer as an address such as https://login.microsoftonline.com/<tenant>/v2.0."
    if parts.scheme == "http" and not (loopback_http and parts.hostname in LOOPBACK):
        return "The issuer's address must start with https://."
    if parts.query or parts.fragment or parts.username or parts.password:
        return "The issuer's address has no query, fragment or password in it."
    return None


def settings_problems(issuer: str, client_id: str, domains: list[str], taken: set[str], loopback_http: bool = False) -> list[str]:
    """Why the settings may not be saved as given. ``taken`` are the domains another organisation signs in with."""
    out: list[str] = []
    problem = issuer_problem(issuer, loopback_http)
    if problem:
        out.append(problem)
    if not client_id.strip():
        out.append("Give the client ID the provider gave when CivilLabPro was registered there.")
    if not domains:
        out.append("Give at least one email domain of the organisation, such as sahyadri.in.")
    if len(domains) > MAX_DOMAINS:
        out.append(f"At most {MAX_DOMAINS} domains.")
    bad = [d for d in domains if not DOMAIN.match(d)]
    if bad:
        out.append(f"Not an email domain: {', '.join(bad)}.")
    public = [d for d in domains if d in PUBLIC_DOMAINS]
    if public:
        out.append(f"{', '.join(public)}: anyone can have an address there, so it cannot be an organisation's domain.")
    clash = [d for d in domains if d in taken]
    if clash:
        out.append(f"{', '.join(clash)} {'is' if len(clash) == 1 else 'are'} already used for single sign-on on this server.")
    return out


def domain_of(email: str) -> str:
    return email.rsplit("@", 1)[-1].strip().lower() if "@" in email else ""


def claims_problem(claims: dict[str, Any], issuer: str, client_id: str, nonce: str, now: float) -> str | None:
    """Why the ID token is not for this sign-in, or None (OpenID Connect Core 1.0, section 3.1.3.7, steps 2, 3, 4, 9, 10, 11)."""
    if claims.get("iss") != issuer:
        return "issued by another issuer"
    aud = claims.get("aud")
    audiences = [aud] if isinstance(aud, str) else aud if isinstance(aud, list) else []
    if client_id not in audiences:
        return "not for this client"
    if len(audiences) > 1 and claims.get("azp") != client_id:
        return "for several clients, and not authorised for this one"
    exp, iat = claims.get("exp"), claims.get("iat")
    if not isinstance(exp, (int, float)) or isinstance(exp, bool) or exp + LEEWAY_S < now:
        return "expired"
    if not isinstance(iat, (int, float)) or isinstance(iat, bool) or iat - LEEWAY_S > now:
        return "issued in the future"
    if claims.get("nonce") != nonce:
        return "not for this sign-in (the nonce)"
    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub or len(sub) > 255:
        return "no subject"
    return None


def email_problem(claims: dict[str, Any], domains: list[str]) -> tuple[str | None, str]:
    """(the error code or None, the email in lower case)."""
    email = claims.get("email")
    if not isinstance(email, str) or "@" not in email or len(email) > 254:
        return "email", ""
    email = email.strip().lower()
    if domain_of(email) not in domains:
        return "email", email
    verified = claims.get("email_verified")
    if verified is False or (isinstance(verified, str) and verified.lower() == "false"):
        return "unverified", email
    return None, email


def subject_key(issuer: str, sub: str) -> str:
    return f"{issuer} {sub}"


def display_name(claims: dict[str, Any], email: str) -> str:
    name = claims.get("name")
    if not isinstance(name, str) or not name.strip():
        parts = [claims.get(k) for k in ("given_name", "family_name")]
        name = " ".join(p for p in parts if isinstance(p, str) and p.strip())
    name = " ".join(str(name).split())[:200]
    return name if len(name) >= 2 else email.split("@")[0][:200]
