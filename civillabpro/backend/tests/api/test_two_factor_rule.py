"""An organisation's rule that everyone signs in with two factors (IDN-018): turned on by an owner who has them, the sessions of
members without them ended, each setting them up at the next sign-in (a password, an invitation or a reset link), turning them
off under the rule signing the person out, and the rule lifted. The codes are worked out here from the keys, at a clock the test
sets."""

import pytest

from app.core import totp
from app.modules.identity import twofactor
from tests.conftest import PASSWORD, register

API = "/api/v1"
T0 = 1_900_000_005.0
ENGINEER = "engineer@sahyadri.example"


@pytest.fixture()
def clock(monkeypatch):
    now = {"t": T0}
    monkeypatch.setattr(twofactor, "clock", lambda: now["t"])
    return now


def _on(client, headers, clock):
    secret = client.post(f"{API}/auth/two-factor/setup", headers=headers, json={"password": PASSWORD}).json()["secret"]
    r = client.post(f"{API}/auth/two-factor/enable", headers=headers, json={"code": totp.totp(secret, clock["t"])})
    assert r.status_code == 200, r.text
    return secret


def _password_step(client, email=ENGINEER, password=PASSWORD, **kw):
    return client.post(f"{API}/auth/login", data={"username": email, "password": password}, **kw)


def _rule(client, headers, on):
    return client.patch(f"{API}/organization", headers=headers, json={"require_two_factor": on})


def _set_up(client, challenge, clock, **kw):
    """Set up the app at sign-in; returns the key and the answer of the step that turns it on."""
    key = client.post(f"{API}/auth/login/two-factor/setup", json={"challenge": challenge})
    assert key.status_code == 200, key.text
    secret = key.json()["secret"]
    return secret, client.post(f"{API}/auth/login/two-factor/enable", json={"challenge": challenge, "code": totp.totp(secret, clock["t"])}, **kw)


def test_the_rule_is_turned_on_only_by_an_owner_who_has_two_factors(client, team, clock):
    before = _password_step(client).json()  # an engineer's session from before the rule
    assert _rule(client, team["admin"], True).status_code == 403  # the organisation's settings are the owner's
    r = _rule(client, team["owner"], True)
    assert r.status_code == 409 and "your own account first" in r.json()["error"]["message"]
    assert client.patch(f"{API}/organization", headers=team["owner"], json={"require_two_factor": None}).status_code == 422
    _on(client, team["owner"], clock)
    owner_session = _password_step(client, "owner@sahyadri.example")
    assert owner_session.status_code == 202  # the owner signs in with a code, as before
    r = _rule(client, team["owner"], True)
    assert r.status_code == 200 and r.json()["require_two_factor"] is True
    assert client.get(f"{API}/organization", headers=team["viewer"]).json()["require_two_factor"] is True
    assert client.get(f"{API}/auth/me", headers=team["engineer"]).json()["organization"]["require_two_factor"] is True
    # the sessions of the four members without two factors end; their access tokens run out by themselves
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": before["refresh_token"]}).status_code == 401
    log = client.get(f"{API}/users/audit", headers=team["owner"]).json()
    assert log[0]["action"] == "organization.two_factor_required" and "4 member(s) set them up" in log[0]["summary"]
    assert _rule(client, team["owner"], True).status_code == 200  # unchanged: no second entry
    assert [x["action"] for x in client.get(f"{API}/users/audit", headers=team["owner"]).json()].count("organization.two_factor_required") == 1
    # another organisation is not touched
    other = register(client, "o@other.example", "Other", "Other Owner")
    assert client.get(f"{API}/organization", headers=other).json()["require_two_factor"] is False
    assert _password_step(client, "o@other.example").status_code == 200


def test_a_member_without_two_factors_sets_them_up_at_sign_in(client, team, clock):
    _on(client, team["owner"], clock)
    _rule(client, team["owner"], True)
    r = _password_step(client)
    body = r.json()
    assert r.status_code == 202 and body["two_factor_setup_required"] is True and body["expires_in"] == 900 and "access_token" not in body
    challenge = body["challenge"]
    # the set-up challenge is not an access token, nor a code step's challenge; nor is a code step's challenge a set-up one
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {challenge}"}).status_code == 401
    assert client.post(f"{API}/auth/login/two-factor", json={"challenge": challenge, "code": "123456"}).json()["error"]["code"] == "sign_in_expired"
    code_challenge = _password_step(client, "owner@sahyadri.example").json()["challenge"]
    assert client.post(f"{API}/auth/login/two-factor/setup", json={"challenge": code_challenge}).json()["error"]["code"] == "sign_in_expired"
    assert client.post(f"{API}/auth/login/two-factor/enable", json={"challenge": challenge, "code": "123456"}).status_code == 409  # no key yet

    first = client.post(f"{API}/auth/login/two-factor/setup", json={"challenge": challenge}).json()
    assert first["uri"].startswith("otpauth://totp/CivilLabPro:engineer@sahyadri.example?secret=") and first["qr_svg"].startswith("<svg")
    # wrong codes are refused on their field and not counted against the account: five do not lock it
    for _ in range(5):
        bad = client.post(f"{API}/auth/login/two-factor/enable", json={"challenge": challenge, "code": "000000"})
        assert bad.status_code == 422 and bad.json()["error"]["details"][0]["field"] == "code"
    # asking again gives a new key and ends the first
    secret, r = _set_up(client, challenge, clock)
    assert secret != first["secret"]
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["access_token"] and out["refresh_token"] and len(out["codes"]) == 10
    me = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {out['access_token']}"}).json()
    assert (me["two_factor"], me["recovery_codes_left"]) == (True, 10)
    log = client.get(f"{API}/users/audit", headers=team["owner"]).json()
    assert log[0]["action"] == "user.two_factor_on" and "at sign-in, as the organisation requires" in log[0]["summary"]
    assert not any(c in str(log) for c in out["codes"]) and secret not in str(log)
    # the challenge is spent: the account now signs in with a code
    assert client.post(f"{API}/auth/login/two-factor/setup", json={"challenge": challenge}).json()["error"]["code"] == "sign_in_expired"
    clock["t"] += 30
    r = _password_step(client)
    assert r.status_code == 202 and r.json()["two_factor_required"] is True
    assert client.post(f"{API}/auth/login/two-factor", json={"challenge": r.json()["challenge"], "code": totp.totp(secret, clock["t"])}).status_code == 200
    users = {u["email"]: u for u in client.get(f"{API}/users", headers=team["owner"]).json()}
    assert users[ENGINEER]["two_factor"] is True and users["viewer@sahyadri.example"]["two_factor"] is False


def test_cookie_mode_and_a_changed_password_at_set_up(client, team, clock):
    _on(client, team["owner"], clock)
    _rule(client, team["owner"], True)
    cookie = {"X-CLP-Session": "cookie"}
    r = _password_step(client, headers=cookie)
    assert r.status_code == 202 and "clp_refresh" not in r.cookies
    _, r = _set_up(client, r.json()["challenge"], clock, headers=cookie)
    assert r.status_code == 200 and r.json()["refresh_token"] is None and "clp_refresh" in r.headers["set-cookie"] and len(r.json()["codes"]) == 10
    # a password changed after the challenge was given ends it
    challenge = _password_step(client, "viewer@sahyadri.example").json()["challenge"]
    assert client.post(f"{API}/auth/change-password", headers=team["viewer"],
                       json={"current_password": PASSWORD, "new_password": "Foundation2027"}).status_code == 204
    assert client.post(f"{API}/auth/login/two-factor/setup", json={"challenge": challenge}).json()["error"]["code"] == "sign_in_expired"


def test_an_invitation_and_a_reset_link_set_them_up(client, team, clock):
    _on(client, team["owner"], clock)
    _rule(client, team["owner"], True)
    invited = client.post(f"{API}/users/invitations", headers=team["owner"],
                          json={"full_name": "New Engineer", "email": "new@sahyadri.example", "role": "engineer"})
    assert invited.status_code == 201, invited.text
    token = invited.json()["link"].split("#token=")[1]
    r = client.post(f"{API}/auth/password-reset/confirm", json={"token": token, "password": "Foundation2027"})
    assert r.status_code == 202 and r.json()["two_factor_setup_required"] is True  # joined, the password set; set up before signing in
    _, done = _set_up(client, r.json()["challenge"], clock)
    assert done.status_code == 200
    engineer = next(u for u in client.get(f"{API}/users", headers=team["owner"]).json() if u["email"] == ENGINEER)
    link = client.post(f"{API}/users/{engineer['id']}/password-link", headers=team["owner"]).json()["link"].split("#token=")[1]
    r = client.post(f"{API}/auth/password-reset/confirm", json={"token": link, "password": "Foundation2027"})
    assert r.status_code == 202 and r.json()["two_factor_setup_required"] is True


def test_turning_off_or_a_reset_under_the_rule_signs_out_to_set_up_again(client, team, clock):
    _on(client, team["owner"], clock)
    _rule(client, team["owner"], True)
    secret, r = _set_up(client, _password_step(client).json()["challenge"], clock)
    session = r.json()
    headers = {"Authorization": f"Bearer {session['access_token']}"}
    clock["t"] += 30
    off = client.post(f"{API}/auth/two-factor/disable", headers=headers, json={"password": PASSWORD, "code": totp.totp(secret, clock["t"])})
    assert off.status_code == 204
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": session["refresh_token"]}).status_code == 401  # signed out
    log = client.get(f"{API}/users/audit", headers=team["owner"]).json()
    assert log[0]["action"] == "user.two_factor_off" and "signed out, to set it up again" in log[0]["summary"]
    r = _password_step(client)
    assert r.status_code == 202 and r.json()["two_factor_setup_required"] is True  # on a new phone, say
    _set_up(client, r.json()["challenge"], clock)
    # an administrator's reset: the same
    engineer = next(u for u in client.get(f"{API}/users", headers=team["owner"]).json() if u["email"] == ENGINEER)
    assert client.post(f"{API}/users/{engineer['id']}/two-factor/reset", headers=team["admin"]).status_code == 200
    assert _password_step(client).json()["two_factor_setup_required"] is True


def test_the_rule_lifted(client, team, clock):
    _on(client, team["owner"], clock)
    _rule(client, team["owner"], True)
    waiting = _password_step(client).json()["challenge"]
    r = _rule(client, team["owner"], False)
    assert r.status_code == 200 and r.json()["require_two_factor"] is False
    assert client.get(f"{API}/users/audit", headers=team["owner"]).json()[0]["action"] == "organization.two_factor_not_required"
    assert _password_step(client).status_code == 200  # the password alone again
    # a set-up begun under the rule ends with it: the person signs in again as the account now asks
    assert client.post(f"{API}/auth/login/two-factor/setup", json={"challenge": waiting}).json()["error"]["code"] == "sign_in_expired"
    assert _password_step(client, "owner@sahyadri.example").status_code == 202  # the owner's own two factors stay on


def test_the_address_limit_counts_refused_set_up_steps(client, team, clock):
    from app.main import app

    _on(client, team["owner"], clock)
    _rule(client, team["owner"], True)
    challenge = _password_step(client).json()["challenge"]
    client.post(f"{API}/auth/login/two-factor/setup", json={"challenge": challenge})
    for _ in range(3):
        client.post(f"{API}/auth/login/two-factor/enable", json={"challenge": challenge, "code": "999999"})
    client.post(f"{API}/auth/login/two-factor/setup", json={"challenge": "x" * 40})
    assert app.state.auth_limiter._windows[("sign-in", "testclient")][1] == 4
