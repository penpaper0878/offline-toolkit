"""Signed JSON web tokens as an OpenID provider issues them (IDN-013), with the standard library alone.

An ID token is a JWS in compact form (RFC 7515): ``BASE64URL(header) . BASE64URL(payload) . BASE64URL(signature)``. Every OpenID
provider signs it with RS256 (OpenID Connect Core 1.0, section 15.1: RS256 must be supported): RSASSA-PKCS1-v1_5 with SHA-256
(RFC 7518, section 3.3; RFC 8017, sections 8.2.2 and 9.2). Verifying it is one modular exponentiation and a comparison with the
padded digest, written out here rather than adding a cryptography package for it, as ``totp.py`` is. Only RS256 is taken: a token
with any other ``alg``, ``none`` included, is refused, and so is a key shorter than 2048 bits.

PKCE (RFC 7636) is here too: the verifier and its S256 challenge.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from typing import Any

# The DER encoding of DigestInfo's AlgorithmIdentifier for SHA-256, before the 32-byte digest (RFC 8017, section 9.2, note 1).
SHA256_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")
MIN_BITS = 2048


class JwsError(ValueError):
    """The token is not a JWS this verifier takes, or its signature does not verify."""


def b64url_decode(text: str) -> bytes:
    if not isinstance(text, str) or any(c in text for c in "=+/ \n"):
        raise JwsError("not base64url")
    try:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except (ValueError, TypeError) as e:
        raise JwsError("not base64url") from e


def b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _int(text: str) -> int:
    return int.from_bytes(b64url_decode(text), "big")


@dataclass(frozen=True)
class Jws:
    header: dict[str, Any]
    payload: dict[str, Any]
    signing_input: bytes
    signature: bytes


def parse(token: str) -> Jws:
    """The three parts of a compact JWS whose header and payload are JSON objects."""
    parts = token.split(".") if isinstance(token, str) else []
    if len(parts) != 3:
        raise JwsError("not a compact JWS")
    try:
        header = json.loads(b64url_decode(parts[0]))
        payload = json.loads(b64url_decode(parts[1]))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise JwsError("the header or the payload is not JSON") from e
    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise JwsError("the header or the payload is not a JSON object")
    return Jws(header, payload, f"{parts[0]}.{parts[1]}".encode("ascii"), b64url_decode(parts[2]))


def emsa_pkcs1_v15(digest: bytes, k: int) -> bytes:
    """EM = 0x00 || 0x01 || PS || 0x00 || T, PS at least 8 bytes of 0xff, T the DigestInfo (RFC 8017, section 9.2)."""
    t = SHA256_PREFIX + digest
    if k < len(t) + 11:
        raise JwsError("the key is too short")
    return b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t


def rsa_public_key(jwk: dict[str, Any]) -> tuple[int, int]:
    """(n, e) of an RSA key in JWK form (RFC 7518, section 6.3.1), at least 2048 bits."""
    if jwk.get("kty") != "RSA" or not isinstance(jwk.get("n"), str) or not isinstance(jwk.get("e"), str):
        raise JwsError("not an RSA key")
    n, e = _int(jwk["n"]), _int(jwk["e"])
    if n.bit_length() < MIN_BITS or e < 3 or e % 2 == 0:
        raise JwsError(f"the key is weaker than RSA {MIN_BITS}")
    return n, e


def verify_rs256(signing_input: bytes, signature: bytes, jwk: dict[str, Any]) -> bool:
    """RSASSA-PKCS1-v1_5 verification with SHA-256 (RFC 8017, section 8.2.2)."""
    n, e = rsa_public_key(jwk)
    k = (n.bit_length() + 7) // 8
    if len(signature) != k:
        return False
    s = int.from_bytes(signature, "big")
    if s >= n:
        return False
    em = pow(s, e, n).to_bytes(k, "big")
    return hmac.compare_digest(em, emsa_pkcs1_v15(hashlib.sha256(signing_input).digest(), k))


def sign_rs256(signing_input: bytes, n: int, d: int) -> bytes:
    """The signature with the private exponent: for tests and the walkthrough's provider only, never with a key that matters (no
    blinding, no CRT)."""
    k = (n.bit_length() + 7) // 8
    m = int.from_bytes(emsa_pkcs1_v15(hashlib.sha256(signing_input).digest(), k), "big")
    return pow(m, d, n).to_bytes(k, "big")


def key_for(jwks: dict[str, Any], kid: str | None) -> dict[str, Any] | None:
    """The provider's signing key for ``kid``: an RSA key for signatures (``use`` sig or absent, ``alg`` RS256 or absent); without a
    ``kid`` in the token, the only such key."""
    keys = [k for k in jwks.get("keys", []) if isinstance(k, dict) and k.get("kty") == "RSA" and k.get("use", "sig") == "sig"
            and k.get("alg", "RS256") == "RS256"]
    if kid is not None:
        return next((k for k in keys if k.get("kid") == kid), None)
    return keys[0] if len(keys) == 1 else None


def verify(token: str, jwks: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """The token's payload, and whether its RS256 signature verifies with the key it names. Raises JwsError for a token that is
    not RS256 or names no key the set holds (the caller fetches the set again once, for a provider that rotated its keys)."""
    jws = parse(token)
    if jws.header.get("alg") != "RS256":
        raise JwsError(f"signed with {jws.header.get('alg')!r}, not RS256")
    if "crit" in jws.header:
        raise JwsError("critical header parameters are not understood")
    kid = jws.header.get("kid")
    key = key_for(jwks, kid if isinstance(kid, str) else None)
    if key is None:
        raise JwsError("no key of the provider's set has this kid")
    return jws.payload, verify_rs256(jws.signing_input, jws.signature, key)


def pkce_pair() -> tuple[str, str]:
    """A code verifier of 43 characters (32 random bytes) and its S256 challenge (RFC 7636, sections 4.1 and 4.2)."""
    verifier = b64url_encode(secrets.token_bytes(32))
    return verifier, pkce_challenge(verifier)


def pkce_challenge(verifier: str) -> str:
    return b64url_encode(hashlib.sha256(verifier.encode("ascii")).digest())
