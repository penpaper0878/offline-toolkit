"""A fake OpenID Connect provider for the single sign-on tests (IDN-013), answering in place of the network.

It signs ID tokens with the RSA key of RFC 7515, Appendix A.2, whose private exponent the RFC publishes: a key for tests and
nothing else. The token endpoint checks what a real provider checks: the code is one it issued for this client and redirect URI,
the PKCE verifier matches the challenge, and the client authenticates as the provider expects.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
import urllib.parse
from typing import Any

from app.core import jws
from app.modules.identity import oidc

N = ("ofgWCuLjybRlzo0tZWJjNiuSfb4p4fAkd_wWJcyQoTbji9k0l8W26mPddxHmfHQp-Vaw-4qPCJrcS2mJPMEzP1Pt0Bm4d4QlL-yRT-SFd2lZS-pCgNMs"
     "D1W_YpRPEwOWvG6b32690r2jZ47soMZo9wGzjb_7OMg0LOL-bSf63kpaSHSXndS5z5rexMdbBYUsLA9e-KXBdQOS-UTo7WTBEMa2R2CapHg665xsmtdV"
     "MTBQY4uDZlxvb3qCo5ZwKh9kG4LT6_I5IhlJH7aGhyxXFvUK-DWNmoudF8NAco9_h9iaGNj8q2ethFkMLs91kzk2PAcDTW9gb54h4FRWyuXpoQ")
D = ("Eq5xpGnNCivDflJsRQBXHx1hdR1k6Ulwe2JZD50LpXyWPEAeP88vLNO97IjlA7_GQ5sLKMgvfTeXZx9SE-7YwVol2NXOoAJe46sui395IW_GO-pWJ1O0"
     "BkTGoVEn2bKVRUCgu-GjBVaYLU6f3l9kJfFNS3E0QbVdxzubSu3Mkqzjkn439X0M_V51gfpRLI9JYanrC4D4qAdGcopV_0ZHHzQlBjudU2QvXt4ehNYT"
     "CBr6XCLQUShb1juUO1ZdiYoFaFQT5Tw8bGUl_x_jTj3ccPDVZFD9pIuhLhBOneufuBiB4cS98l2SR_RQyGWSeWjnczT0QU91p1DhOVRuOopznQ")
ISSUER = "https://idp.sahyadri.example"
CLIENT_ID = "civillabpro"
SECRET = "provider-secret-0123456789"


def _int(text: str) -> int:
    return int.from_bytes(jws.b64url_decode(text), "big")


class FakeProvider:
    def __init__(self, monkeypatch: Any, auth_methods: list[str] | None = None) -> None:
        self.kid = "key-2026"
        self.published = [self.kid]
        self.auth_methods = auth_methods
        self.codes: dict[str, dict[str, Any]] = {}
        self.fetches: list[str] = []
        self.secret: str | None = SECRET
        self.down = False
        monkeypatch.setattr(oidc, "_fetch", self.fetch)
        oidc.clear_cache()

    def discovery(self) -> dict[str, Any]:
        doc: dict[str, Any] = {
            "issuer": ISSUER, "authorization_endpoint": f"{ISSUER}/authorize", "token_endpoint": f"{ISSUER}/token", "jwks_uri": f"{ISSUER}/jwks",
            "response_types_supported": ["code"], "id_token_signing_alg_values_supported": ["RS256"], "code_challenge_methods_supported": ["S256"],
        }
        if self.auth_methods is not None:
            doc["token_endpoint_auth_methods_supported"] = self.auth_methods
        return doc

    def fetch(self, url: str, form: dict[str, str] | None = None, headers: dict[str, str] | None = None) -> dict[str, Any]:
        self.fetches.append(url)
        if self.down:
            raise oidc.OidcError("provider", "idp.sahyadri.example could not be reached (URLError)")
        if url == f"{ISSUER}/.well-known/openid-configuration":
            return self.discovery()
        if url == f"{ISSUER}/jwks":
            return {"keys": [{"kty": "RSA", "use": "sig", "alg": "RS256", "kid": k, "n": N, "e": "AQAB"} for k in self.published]}
        if url == f"{ISSUER}/token":
            return self.token(form or {}, headers or {})
        raise oidc.OidcError("provider", f"{url} answered HTTP 404")

    # --- the browser at the provider: signs in and comes back with a code
    def authorize(self, url: str, sub: str, email: str | None, **claims: Any) -> dict[str, str]:
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        assert url.startswith(f"{ISSUER}/authorize?") and q["response_type"] == "code" and q["code_challenge_method"] == "S256"
        assert q["client_id"] == CLIENT_ID and "openid" in q["scope"].split()
        code = secrets.token_urlsafe(16)
        body: dict[str, Any] = {"iss": ISSUER, "aud": CLIENT_ID, "sub": sub, "nonce": q["nonce"], "iat": int(time.time()), "exp": int(time.time()) + 300}
        if email is not None:
            body["email"] = email
        body.update(claims)
        self.codes[code] = {"claims": {k: v for k, v in body.items() if v is not None}, "challenge": q["code_challenge"], "redirect_uri": q["redirect_uri"]}
        return {"code": code, "state": q["state"]}

    def token(self, form: dict[str, str], headers: dict[str, str]) -> dict[str, Any]:
        grant = self.codes.pop(form.get("code", ""), None)
        if grant is None or form.get("grant_type") != "authorization_code" or form.get("redirect_uri") != grant["redirect_uri"]:
            raise oidc.OidcError("provider", "/token answered HTTP 400")
        verifier = form.get("code_verifier", "")
        if jws.b64url_encode(hashlib.sha256(verifier.encode()).digest()) != grant["challenge"]:
            raise oidc.OidcError("provider", "/token answered HTTP 400")
        basic = headers.get("Authorization", "")
        if self.secret is None:
            assert not basic and "client_secret" not in form and form.get("client_id") == CLIENT_ID
        elif self.auth_methods == ["client_secret_post"]:
            assert not basic and form.get("client_secret") == self.secret
        else:
            assert basic == "Basic " + base64.b64encode(f"{CLIENT_ID}:{self.secret}".encode()).decode() and "client_secret" not in form
        return {"access_token": "at", "token_type": "Bearer", "id_token": self.sign(grant["claims"])}

    def sign(self, claims: dict[str, Any], header: dict[str, Any] | None = None) -> str:
        h = jws.b64url_encode(json.dumps(header or {"alg": "RS256", "kid": self.kid, "typ": "JWT"}).encode())
        p = jws.b64url_encode(json.dumps(claims).encode())
        return f"{h}.{p}.{jws.b64url_encode(jws.sign_rs256(f'{h}.{p}'.encode(), _int(N), _int(D)))}"
