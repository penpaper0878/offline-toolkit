"""RS256 verification and PKCE with the standard library (IDN-013), against the RFCs' own examples."""

import json

import pytest

from app.core import jws

# RFC 7515, Appendix A.2: the RSA key, the JWS Protected Header {"alg":"RS256"}, the payload of A.1 and the signature.
A2_KEY = {
    "kty": "RSA",
    "n": "ofgWCuLjybRlzo0tZWJjNiuSfb4p4fAkd_wWJcyQoTbji9k0l8W26mPddxHmfHQp-Vaw-4qPCJrcS2mJPMEzP1Pt0Bm4d4QlL-yRT-SFd2lZS-pCgNMs"
         "D1W_YpRPEwOWvG6b32690r2jZ47soMZo9wGzjb_7OMg0LOL-bSf63kpaSHSXndS5z5rexMdbBYUsLA9e-KXBdQOS-UTo7WTBEMa2R2CapHg665xsmtdV"
         "MTBQY4uDZlxvb3qCo5ZwKh9kG4LT6_I5IhlJH7aGhyxXFvUK-DWNmoudF8NAco9_h9iaGNj8q2ethFkMLs91kzk2PAcDTW9gb54h4FRWyuXpoQ",
    "e": "AQAB",
}
A2_D = ("Eq5xpGnNCivDflJsRQBXHx1hdR1k6Ulwe2JZD50LpXyWPEAeP88vLNO97IjlA7_GQ5sLKMgvfTeXZx9SE-7YwVol2NXOoAJe46sui395IW_GO-pWJ1O0"
        "BkTGoVEn2bKVRUCgu-GjBVaYLU6f3l9kJfFNS3E0QbVdxzubSu3Mkqzjkn439X0M_V51gfpRLI9JYanrC4D4qAdGcopV_0ZHHzQlBjudU2QvXt4ehNYT"
        "CBr6XCLQUShb1juUO1ZdiYoFaFQT5Tw8bGUl_x_jTj3ccPDVZFD9pIuhLhBOneufuBiB4cS98l2SR_RQyGWSeWjnczT0QU91p1DhOVRuOopznQ")
A2_HEADER = "eyJhbGciOiJSUzI1NiJ9"
A2_PAYLOAD = "eyJpc3MiOiJqb2UiLA0KICJleHAiOjEzMDA4MTkzODAsDQogImh0dHA6Ly9leGFtcGxlLmNvbS9pc19yb290Ijp0cnVlfQ"
A2_SIGNATURE = bytes([
    112, 46, 33, 137, 67, 232, 143, 209, 30, 181, 216, 45, 191, 120, 69, 243, 65, 6, 174, 27, 129, 255, 247, 115, 17, 22, 173, 209,
    113, 125, 131, 101, 109, 66, 10, 253, 60, 150, 238, 221, 115, 162, 102, 62, 81, 102, 104, 123, 0, 11, 135, 34, 110, 1, 135, 237,
    16, 115, 249, 69, 229, 130, 173, 252, 239, 22, 216, 90, 121, 142, 232, 198, 109, 219, 61, 184, 151, 91, 23, 208, 148, 2, 190, 237,
    213, 217, 217, 112, 7, 16, 141, 178, 129, 96, 213, 248, 4, 12, 167, 68, 87, 98, 184, 31, 190, 127, 249, 217, 46, 10, 231, 111, 36,
    242, 91, 51, 187, 230, 244, 74, 230, 30, 177, 4, 10, 203, 32, 4, 77, 62, 249, 18, 142, 212, 1, 48, 121, 91, 212, 189, 59, 65, 238,
    202, 208, 102, 171, 101, 25, 129, 253, 228, 141, 247, 127, 55, 45, 195, 139, 159, 175, 221, 59, 239, 177, 139, 93, 163, 204, 60,
    46, 176, 47, 158, 58, 65, 214, 18, 202, 173, 21, 145, 18, 115, 160, 95, 35, 185, 232, 56, 250, 175, 132, 157, 105, 132, 41, 239,
    90, 30, 136, 121, 130, 54, 195, 212, 14, 96, 69, 34, 165, 68, 200, 242, 122, 122, 45, 184, 6, 99, 209, 108, 247, 202, 234, 86, 222,
    64, 92, 178, 33, 90, 69, 178, 194, 85, 102, 181, 90, 193, 167, 72, 160, 112, 223, 200, 163, 42, 70, 149, 67, 208, 25, 238, 251, 71])
A2_TOKEN = f"{A2_HEADER}.{A2_PAYLOAD}.{jws.b64url_encode(A2_SIGNATURE)}"


def test_the_rfc_7515_rs256_example_verifies():
    signing_input = f"{A2_HEADER}.{A2_PAYLOAD}".encode()
    assert jws.verify_rs256(signing_input, A2_SIGNATURE, A2_KEY)
    payload, ok = jws.verify(A2_TOKEN, {"keys": [A2_KEY]})
    assert ok and payload == {"iss": "joe", "exp": 1300819380, "http://example.com/is_root": True}
    # PKCS #1 v1.5 is deterministic: the private exponent gives back the RFC's signature byte for byte
    n, d = jws.rsa_public_key(A2_KEY)[0], int.from_bytes(jws.b64url_decode(A2_D), "big")
    assert jws.sign_rs256(signing_input, n, d) == A2_SIGNATURE


def test_anything_altered_fails():
    signing_input = f"{A2_HEADER}.{A2_PAYLOAD}".encode()
    flipped = bytearray(A2_SIGNATURE)
    flipped[-1] ^= 1
    assert not jws.verify_rs256(signing_input, bytes(flipped), A2_KEY)
    assert not jws.verify_rs256(signing_input + b"x", A2_SIGNATURE, A2_KEY)
    assert not jws.verify_rs256(signing_input, A2_SIGNATURE[1:], A2_KEY)  # the wrong length
    n = jws.rsa_public_key(A2_KEY)[0]
    assert not jws.verify_rs256(signing_input, (n + 1).to_bytes(256, "big"), A2_KEY)  # not below the modulus
    other = dict(A2_KEY, e="AQAD")  # 65539
    assert not jws.verify_rs256(signing_input, A2_SIGNATURE, other)
    forged = jws.b64url_encode(json.dumps({"iss": "joe", "exp": 9999999999, "http://example.com/is_root": True}).encode())
    assert jws.verify(f"{A2_HEADER}.{forged}.{jws.b64url_encode(A2_SIGNATURE)}", {"keys": [A2_KEY]})[1] is False


@pytest.mark.parametrize(("header", "problem"), [
    ({"alg": "none"}, "not RS256"),
    ({"alg": "HS256"}, "not RS256"),
    ({"alg": "RS512"}, "not RS256"),
    ({"alg": "RS256", "crit": ["exp"]}, "critical"),
    ({"alg": "RS256", "kid": "unknown"}, "no key"),
])
def test_only_rs256_with_a_known_key_is_taken(header, problem):
    token = f"{jws.b64url_encode(json.dumps(header).encode())}.{A2_PAYLOAD}.{jws.b64url_encode(A2_SIGNATURE)}"
    with pytest.raises(jws.JwsError, match=problem):
        jws.verify(token, {"keys": [dict(A2_KEY, kid="k1")]})


def test_keys_and_tokens_out_of_shape_are_refused():
    for bad in ["", "a.b", "a.b.c.d", f"{A2_HEADER}.{A2_PAYLOAD}.a=b", "W10.W10.AA"]:  # W10 is "[]": not an object
        with pytest.raises(jws.JwsError):
            jws.verify(bad, {"keys": [A2_KEY]})
    with pytest.raises(jws.JwsError, match="weaker"):
        jws.rsa_public_key({"kty": "RSA", "n": jws.b64url_encode((2**1023 + 1).to_bytes(128, "big")), "e": "AQAB"})
    with pytest.raises(jws.JwsError, match="not an RSA key"):
        jws.rsa_public_key({"kty": "EC", "crv": "P-256", "x": "AA", "y": "AA"})
    # a key for encryption, or for another algorithm, is not a signing key; two keys and no kid name neither
    assert jws.key_for({"keys": [dict(A2_KEY, use="enc")]}, None) is None
    assert jws.key_for({"keys": [dict(A2_KEY, alg="RS384")]}, None) is None
    assert jws.key_for({"keys": [dict(A2_KEY, kid="a"), dict(A2_KEY, kid="b")]}, None) is None
    assert jws.key_for({"keys": [dict(A2_KEY, kid="a"), dict(A2_KEY, kid="b")]}, "b")["kid"] == "b"


def test_pkce_s256_as_rfc_7636_appendix_b_computes_it():
    assert jws.pkce_challenge("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk") == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
    verifier, challenge = jws.pkce_pair()
    assert len(verifier) == 43 and jws.pkce_challenge(verifier) == challenge
