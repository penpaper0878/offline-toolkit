"""The refresh token as an httpOnly cookie (IDN-012, D49). A client that asks with ``X-CLP-Session: cookie`` gets the token as a
cookie that script cannot read and none in the body; the cookie goes only to the auth endpoints and is read only with the header.
Any other client keeps the token in the body (tests/api/test_auth.py)."""

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import PASSWORD

COOKIE_MODE = {"X-CLP-Session": "cookie"}
REGISTER = {"organization_name": "Sahyadri Consultants", "full_name": "Asha Owner", "email": "owner@sahyadri.example", "password": PASSWORD}


def _set_cookie(r) -> dict[str, str]:
    """The response's clp_refresh cookie: its value under "value", and its attributes in lower case."""
    found = [h for h in r.headers.get_list("set-cookie") if h.startswith("clp_refresh=")]
    assert len(found) == 1, r.headers.get_list("set-cookie")
    first, *attrs = [part.strip() for part in found[0].split(";")]
    out = {"value": first.split("=", 1)[1]}
    for a in attrs:
        k, _, v = a.partition("=")
        out[k.lower()] = v.strip('"')
    return out


def _login(client, headers=COOKIE_MODE):
    return client.post("/api/v1/auth/login", headers=headers, data={"username": REGISTER["email"], "password": PASSWORD})


def test_signing_up_and_in_set_an_http_only_cookie_and_leave_the_token_out_of_the_body(client):
    r = client.post("/api/v1/auth/register", headers=COOKIE_MODE, json=REGISTER)
    assert r.status_code == 201 and r.json()["refresh_token"] is None
    c = _set_cookie(r)
    assert len(c["value"]) > 20 and c["path"] == "/api/v1/auth" and c["samesite"] == "strict" and "httponly" in c
    assert c["max-age"] == str(14 * 86400) and "secure" not in c  # plain http here, as the desktop app is
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.status_code == 200
    r = _login(client)
    assert r.status_code == 200 and r.json()["refresh_token"] is None and _set_cookie(r)["value"] != c["value"]
    # without the header, the token is in the body and no cookie is set, as before
    r = _login(client, headers={})
    assert r.json()["refresh_token"] and not [h for h in r.headers.get_list("set-cookie") if h.startswith("clp_refresh=")]


def test_the_cookie_is_rotated_and_a_reused_one_ends_every_session(client):
    first = _set_cookie(client.post("/api/v1/auth/register", headers=COOKIE_MODE, json=REGISTER))["value"]
    r = client.post("/api/v1/auth/refresh", headers=COOKIE_MODE)  # the client's jar sends the cookie
    assert r.status_code == 200 and r.json()["refresh_token"] is None and r.json()["access_token"]
    second = _set_cookie(r)["value"]
    assert second != first
    # the first cookie again (a copy taken before it was rotated): treated as theft, so the second stops working too
    assert client.post("/api/v1/auth/refresh", headers={**COOKIE_MODE, "Cookie": f"clp_refresh={first}"}).status_code == 401
    assert client.post("/api/v1/auth/refresh", headers={**COOKIE_MODE, "Cookie": f"clp_refresh={second}"}).status_code == 401


def test_the_cookie_is_read_only_with_the_header(client):
    """A form or link on another site can make the browser send the cookie (were it not SameSite) but not the header."""
    client.post("/api/v1/auth/register", headers=COOKIE_MODE, json=REGISTER)
    r = client.post("/api/v1/auth/refresh")
    assert r.status_code == 401 and r.json()["error"]["message"] == "Your session has ended. Sign in again."
    assert client.post("/api/v1/auth/refresh", headers=COOKIE_MODE).status_code == 200


def test_signing_out_revokes_the_cookie_and_removes_it(client):
    client.post("/api/v1/auth/register", headers=COOKIE_MODE, json=REGISTER)
    token = _set_cookie(client.post("/api/v1/auth/refresh", headers=COOKIE_MODE))["value"]
    r = client.post("/api/v1/auth/logout", headers=COOKIE_MODE)
    assert r.status_code == 204
    gone = _set_cookie(r)
    assert gone["value"] in ("", '""') and gone["max-age"] == "0" and gone["path"] == "/api/v1/auth"
    assert client.post("/api/v1/auth/refresh", headers={**COOKIE_MODE, "Cookie": f"clp_refresh={token}"}).status_code == 401
    # signing out with no session left is harmless
    assert client.post("/api/v1/auth/logout", headers=COOKIE_MODE).status_code == 204


def test_a_token_kept_by_an_earlier_version_moves_into_the_cookie(client):
    """The client before IDN-012 kept the token in local storage: it is sent once in the body, in cookie mode, and comes back as a cookie."""
    old = client.post("/api/v1/auth/register", json=REGISTER).json()["refresh_token"]
    r = client.post("/api/v1/auth/refresh", headers=COOKIE_MODE, json={"refresh_token": old})
    assert r.status_code == 200 and r.json()["refresh_token"] is None
    _set_cookie(r)
    assert client.post("/api/v1/auth/refresh", headers=COOKIE_MODE).status_code == 200
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": old}).status_code == 401  # rotated


def test_the_cookie_is_secure_over_https_and_another_origin_cannot_send_the_header(client):
    with TestClient(app, base_url="https://testserver") as https:
        c = _set_cookie(https.post("/api/v1/auth/register", headers=COOKIE_MODE, json=REGISTER))
        assert "secure" in c and "httponly" in c
    preflight = client.options("/api/v1/auth/refresh", headers={"Origin": "https://elsewhere.example", "Access-Control-Request-Method": "POST",
                                                                 "Access-Control-Request-Headers": "x-clp-session"})
    assert preflight.status_code == 400 and "access-control-allow-origin" not in preflight.headers
