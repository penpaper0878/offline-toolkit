"""Talking to an OpenID Connect provider (IDN-013): discovery, its keys, the code exchanged for the ID token, the token verified.

The authorization code flow with PKCE (OpenID Connect Core 1.0, section 3.1; RFC 7636): the browser goes to the provider's
authorization endpoint and comes back with a code; the server exchanges the code at the token endpoint, directly, for the ID token,
and verifies its RS256 signature with the provider's published keys (``core/jws.py``) and its claims (``domain/sso.py``).

Requests go out with the standard library, ten seconds each, at most a megabyte read. The discovery document and the keys are kept
an hour; the keys are fetched again at once when a token names one the set does not hold (the provider has rotated them). Nothing
the provider sends back is logged: a failure is logged by its kind alone.
"""

from __future__ import annotations

import base64
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from app.core import jws
from app.core.config import get_settings
from app.modules.identity.domain import sso as rules
from app.modules.identity.models import SsoConfig

log = logging.getLogger("clp.sso")
TIMEOUT_S = 10
MAX_BYTES = 1_000_000
CACHE_S = 3600
_cache: dict[str, tuple[float, dict[str, Any]]] = {}


class OidcError(Exception):
    """A sign-in the provider's side did not complete: ``code`` is one of ``domain/sso.ERRORS``, ``detail`` for the log and the owner."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code, self.detail = code, detail


def clear_cache() -> None:
    _cache.clear()


def loopback_http() -> bool:
    """A provider at a plain http address on this machine: for trying one out, never in production."""
    return get_settings().env != "production"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A provider's endpoints answer where they are named: a redirect (to plain http, or inside the network) is refused."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def _fetch(url: str, form: dict[str, str] | None = None, headers: dict[str, str] | None = None) -> dict[str, Any]:
    """GET (or POST the form) and read a JSON object, following no redirect. A provider on this machine is reached directly, past
    any proxy."""
    host = urllib.parse.urlsplit(url).hostname or ""
    handlers: list[urllib.request.BaseHandler] = [_NoRedirect()]
    if host in rules.LOOPBACK:
        handlers.append(urllib.request.ProxyHandler({}))
    data = urllib.parse.urlencode(form).encode() if form is not None else None
    request = urllib.request.Request(url, data=data, headers={"Accept": "application/json", "User-Agent": "CivilLabPro-OS", **(headers or {})})
    try:
        with urllib.request.build_opener(*handlers).open(request, timeout=TIMEOUT_S) as r:
            body = r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        raise OidcError("provider", f"{urllib.parse.urlsplit(url).path or '/'} answered HTTP {e.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise OidcError("provider", f"{host} could not be reached ({type(e).__name__})") from None
    if len(body) > MAX_BYTES:
        raise OidcError("provider", "the answer is larger than a megabyte")
    try:
        out = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise OidcError("provider", "the answer is not JSON") from None
    if not isinstance(out, dict):
        raise OidcError("provider", "the answer is not a JSON object")
    return out


def _cached(key: str, load: Any, refresh: bool = False) -> dict[str, Any]:
    hit = _cache.get(key)
    if hit and not refresh and time.monotonic() - hit[0] < CACHE_S:
        return hit[1]
    value = load()
    _cache[key] = (time.monotonic(), value)
    return value


def _endpoint(doc: dict[str, Any], name: str) -> str:
    url = doc.get(name)
    parts = urllib.parse.urlsplit(url) if isinstance(url, str) else None
    if parts is None or not parts.hostname or parts.scheme not in ("https", "http") or parts.fragment:
        raise OidcError("provider", f"the discovery document has no usable {name}")
    if parts.scheme == "http" and not (loopback_http() and parts.hostname in rules.LOOPBACK):
        raise OidcError("provider", f"the {name} is not https")
    return str(url)


def discover(issuer: str, refresh: bool = False) -> dict[str, Any]:
    """The provider's discovery document (OpenID Connect Discovery 1.0, section 4), its issuer the one configured (section 4.3)."""
    issuer = issuer.strip()
    problem = rules.issuer_problem(issuer, loopback_http())
    if problem:
        raise OidcError("provider", problem)

    def load() -> dict[str, Any]:
        doc = _fetch(issuer.rstrip("/") + "/.well-known/openid-configuration")
        if doc.get("issuer") != issuer:
            raise OidcError("provider", f"the discovery document names the issuer {str(doc.get('issuer'))[:200]!r}, not {issuer!r}")
        for name in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            _endpoint(doc, name)
        algs = doc.get("id_token_signing_alg_values_supported")
        if isinstance(algs, list) and "RS256" not in algs:
            raise OidcError("provider", "the provider does not sign ID tokens with RS256")
        types = doc.get("response_types_supported")
        if isinstance(types, list) and "code" not in types:
            raise OidcError("provider", "the provider does not offer the authorization code flow")
        return doc

    return _cached(f"discovery {issuer}", load, refresh)


def keys(doc: dict[str, Any], refresh: bool = False) -> dict[str, Any]:
    uri = doc["jwks_uri"]
    return _cached(f"jwks {uri}", lambda: _fetch(uri), refresh)


def summary(issuer: str) -> dict[str, Any]:
    """What a test of the provider found, for the owner's settings card."""
    doc = discover(issuer, refresh=True)
    found = keys(doc, refresh=True)
    signing = [k for k in found.get("keys", []) if isinstance(k, dict) and jws.key_for({"keys": [k]}, None) is not None]
    methods = doc.get("code_challenge_methods_supported")
    return {"issuer": doc["issuer"], "authorization_endpoint": doc["authorization_endpoint"], "token_endpoint": doc["token_endpoint"],
            "jwks_uri": doc["jwks_uri"], "signing_keys": len(signing), "pkce": not isinstance(methods, list) or "S256" in methods}


def authorization_url(config: SsoConfig, redirect_uri: str, state: str, nonce: str, challenge: str, email: str) -> str:
    doc = discover(config.issuer)
    query = urllib.parse.urlencode({
        "response_type": "code", "client_id": config.client_id, "redirect_uri": redirect_uri, "scope": "openid email profile",
        "state": state, "nonce": nonce, "code_challenge": challenge, "code_challenge_method": "S256", "login_hint": email,
    })
    url = doc["authorization_endpoint"]
    return f"{url}{'&' if '?' in url else '?'}{query}"


def _exchange(config: SsoConfig, doc: dict[str, Any], code: str, verifier: str, redirect_uri: str) -> str:
    """The ID token for the code (RFC 6749, section 4.1.3): the client authenticated by HTTP Basic (the default, section 2.3.1) or,
    where the provider takes only that, in the form; a public client by PKCE alone."""
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri, "code_verifier": verifier, "client_id": config.client_id}
    headers: dict[str, str] = {}
    if config.client_secret:
        methods = doc.get("token_endpoint_auth_methods_supported")
        if isinstance(methods, list) and "client_secret_basic" not in methods and "client_secret_post" in methods:
            form["client_secret"] = config.client_secret
        else:
            pair = f"{urllib.parse.quote(config.client_id, safe='')}:{urllib.parse.quote(config.client_secret, safe='')}"
            headers["Authorization"] = "Basic " + base64.b64encode(pair.encode()).decode()
    answer = _fetch(doc["token_endpoint"], form, headers)
    token = answer.get("id_token")
    if not isinstance(token, str):
        raise OidcError("provider", "the token endpoint gave no ID token")
    return token


def sign_in(config: SsoConfig, code: str, verifier: str, nonce: str, redirect_uri: str, now: float | None = None) -> dict[str, Any]:
    """The verified claims of the ID token the code is exchanged for."""
    doc = discover(config.issuer)
    token = _exchange(config, doc, code, verifier, redirect_uri)
    try:
        try:
            claims, good = jws.verify(token, keys(doc))
        except jws.JwsError as e:
            if "no key" not in str(e):
                raise
            claims, good = jws.verify(token, keys(doc, refresh=True))  # the provider has rotated its keys
    except jws.JwsError as e:
        raise OidcError("token", f"the ID token: {e}") from None
    if not good:
        raise OidcError("token", "the ID token's signature does not verify")
    problem = rules.claims_problem(claims, config.issuer, config.client_id, nonce, time.time() if now is None else now)
    if problem:
        raise OidcError("token", f"the ID token is {problem}")
    return claims
