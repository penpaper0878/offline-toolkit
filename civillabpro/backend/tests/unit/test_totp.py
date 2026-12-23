"""Two-factor codes (IDN-015): the published test vectors of RFC 4226 and RFC 6238, the window, replays, recovery codes, the
otpauth address and the QR code's structure."""

import base64
import time
from urllib.parse import parse_qs, urlparse

import pytest

from app.core import totp
from app.modules.identity import qr

RFC_KEY = b"12345678901234567890"  # the ASCII key of both RFCs' test vectors (SHA-1)
RFC_SECRET = base64.b32encode(RFC_KEY).decode()


def test_hotp_against_rfc_4226_appendix_d():
    want = ["755224", "287082", "359152", "969429", "338314", "254676", "287922", "162583", "399871", "520489"]
    assert [totp.hotp(RFC_KEY, c) for c in range(10)] == want


@pytest.mark.parametrize(("t", "code"), [(59, "94287082"), (1111111109, "07081804"), (1111111111, "14050471"), (1234567890, "89005924"),
                                         (2000000000, "69279037"), (20000000000, "65353130")])
def test_totp_against_rfc_6238_appendix_b(t, code):
    assert totp.totp(RFC_SECRET, t, digits=8) == code
    assert totp.totp(RFC_SECRET, t) == code[-6:]  # six digits: the same value modulo 10^6


def test_a_code_is_taken_one_step_either_side_and_never_twice():
    s = totp.new_secret()
    t = 1_800_000_015.0
    now = totp.step_at(t)
    assert totp.match(s, totp.totp(s, t), t) == now
    assert totp.match(s, totp.totp(s, t - 30), t) == now - 1 and totp.match(s, totp.totp(s, t + 30), t) == now + 1
    assert totp.match(s, totp.totp(s, t - 60), t) is None and totp.match(s, totp.totp(s, t + 60), t) is None
    assert totp.match(s, totp.totp(s, t), t, last_step=now) is None  # used already
    assert totp.match(s, totp.totp(s, t - 30), t, last_step=now) is None  # an earlier step after a later one
    spaced = totp.totp(s, t)
    assert totp.match(s, f"{spaced[:3]} {spaced[3:]}", t) == now  # as some apps show it
    assert totp.match(s, "12345", t) is None and totp.match(s, "abcdef", t) is None


def test_secrets_and_the_otpauth_address():
    s = totp.new_secret()
    assert len(s) == 32 and len(totp.secret_bytes(s)) == 20 and totp.secret_bytes(s.lower()[:16] + " " + s[16:]) == totp.secret_bytes(s)
    uri = totp.provisioning_uri(s, "asha@sahyadri.example", "CivilLabPro")
    u = urlparse(uri)
    assert (u.scheme, u.netloc, u.path) == ("otpauth", "totp", "/CivilLabPro:asha@sahyadri.example")
    assert parse_qs(u.query) == {"secret": [s], "issuer": ["CivilLabPro"], "algorithm": ["SHA1"], "digits": ["6"], "period": ["30"]}
    assert "%20" in totp.provisioning_uri(s, "a b@x.example", "Civil Lab")  # spaces quoted, as the apps expect


def test_recovery_codes():
    codes = totp.new_recovery_codes()
    assert len(codes) == 10 and len(set(codes)) == 10
    for c in codes:
        assert len(c) == 11 and c[5] == "-" and totp.looks_like_recovery(c)
        assert totp.recovery_digest(c) == totp.recovery_digest(c.upper().replace("-", " "))
    assert not totp.looks_like_recovery("123456") and not totp.looks_like_recovery("abcde-fghi0")  # 0 and i are not in the alphabet


def test_the_qr_code_has_its_finder_patterns_and_quiet_zone():
    uri = totp.provisioning_uri(totp.new_secret(), "asha@sahyadri.example", "CivilLabPro")
    m = qr.matrix(uri)
    n = len(m)
    assert n == 49 and all(len(r) == n for r in m)  # version 8 at level M holds an address of this length
    for r0, c0 in ((0, 0), (0, n - 7), (n - 7, 0)):  # three 7 x 7 finders: a dark ring, a light ring, a dark 3 x 3 core
        for r in range(7):
            for c in range(7):
                ring = max(abs(r - 3), abs(c - 3))
                assert m[r0 + r][c0 + c] == (ring != 2), (r0, c0, r, c)
    svg = qr.svg(uri)
    assert svg.startswith("<svg") and f'viewBox="0 0 {n + 8} {n + 8}"' in svg and 'fill="#fff"' in svg


def test_the_clock_is_real_seconds():
    assert abs(totp.step_at(time.time()) - int(time.time()) // 30) <= 1
