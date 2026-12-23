"""Time-based one-time passwords for two-factor sign-in (IDN-015), and the recovery codes kept beside them.

The codes are those of RFC 6238 (TOTP) over RFC 4226 (HOTP) with the parameters every authenticator app takes by default:
HMAC-SHA-1, a 30-second time step counted from the Unix epoch, and six digits. A code is accepted for the step it is entered
in and for one step either side, so a clock 30 seconds out, or a code typed as it changes, still works; a step once used is
not accepted again (the caller keeps the last step used), so a code seen over a shoulder cannot be replayed.

Recovery codes are ten random codes of ten characters, shown once; each signs in once in place of a code. Only their SHA-256
digests are kept. Pure: the standard library only, and the time is given by the caller.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
from urllib.parse import quote, urlencode

STEP_S = 30  # RFC 6238 section 4: X, the time step, 30 seconds by default
DIGITS = 6  # RFC 4226 section 5.3: the code's length; 6 is what authenticator apps take by default
WINDOW = 1  # steps accepted either side of the current one (RFC 6238 section 5.2 allows for a step of delay)
SECRET_BYTES = 20  # 160 bits, the length of an HMAC-SHA-1 key (RFC 4226 section 4, R6, recommends 160)

RECOVERY_COUNT = 10
RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o, 1/l/i: read off paper without doubt
RECOVERY_LENGTH = 10  # two groups of five: about 49 bits each


def new_secret() -> str:
    """A random key, in base32 as authenticator apps take it (32 characters, no padding)."""
    return base64.b32encode(secrets.token_bytes(SECRET_BYTES)).decode("ascii").rstrip("=")


def secret_bytes(secret: str) -> bytes:
    """The key from its base32 form, as typed: spaces ignored, any case, padding optional."""
    s = secret.replace(" ", "").upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def hotp(key: bytes, counter: int, digits: int = DIGITS) -> str:
    """RFC 4226 section 5.3: HMAC-SHA-1 of the 8-byte counter, truncated dynamically to 31 bits, the last ``digits`` digits."""
    mac = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = mac[-1] & 0x0F  # the low 4 bits of the last byte
    value = struct.unpack(">I", mac[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10**digits).zfill(digits)


def step_at(t: float, step: int = STEP_S) -> int:
    """RFC 6238 section 4.2: T = floor((time - T0) / X), T0 = 0."""
    return int(t // step)


def totp(secret: str, t: float, digits: int = DIGITS, step: int = STEP_S) -> str:
    """The code for the time ``t`` (Unix seconds)."""
    return hotp(secret_bytes(secret), step_at(t, step), digits)


def clean_code(code: str) -> str:
    """A code as typed, without the spaces and dashes some apps show in it."""
    return code.replace(" ", "").replace("-", "").strip()


def match(secret: str, code: str, t: float, last_step: int = 0) -> int | None:
    """The step the code belongs to, if it is the code of the current step or one either side and later than ``last_step``;
    otherwise none. Each candidate is compared in constant time."""
    code = clean_code(code)
    if len(code) != DIGITS or not code.isdigit():
        return None
    key = secret_bytes(secret)
    now = step_at(t)
    found = None
    for s in range(now - WINDOW, now + WINDOW + 1):
        if hmac.compare_digest(hotp(key, s), code) and s > last_step and found is None:
            found = s
    return found


def provisioning_uri(secret: str, account: str, issuer: str) -> str:
    """The otpauth:// address an authenticator app reads from the QR code (the Key Uri Format of Google Authenticator, which the
    other apps follow): the label "issuer:account", and the issuer again as a parameter."""
    label = quote(f"{issuer}:{account}", safe="@:")
    query = urlencode({"secret": secret, "issuer": issuer, "algorithm": "SHA1", "digits": DIGITS, "period": STEP_S}, quote_via=quote)
    return f"otpauth://totp/{label}?{query}"


def new_recovery_codes(n: int = RECOVERY_COUNT) -> list[str]:
    """``n`` random codes, each "abcde-fghjk"."""
    out = []
    for _ in range(n):
        raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(RECOVERY_LENGTH))
        out.append(f"{raw[:5]}-{raw[5:]}")
    return out


def recovery_digest(code: str) -> str:
    """What is kept of a recovery code: the SHA-256 of it as typed, without spaces or dashes and in lower case."""
    return hashlib.sha256(clean_code(code).lower().encode("ascii", "ignore")).hexdigest()


def looks_like_recovery(code: str) -> bool:
    c = clean_code(code).lower()
    return len(c) == RECOVERY_LENGTH and all(ch in RECOVERY_ALPHABET for ch in c)
