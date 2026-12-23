"""Two-factor sign-in with an authenticator app (IDN-015): set up, sign in in two steps, recovery codes, the lockout, reset
links, turning it off and an administrator's reset. The codes are worked out here from the key the set-up returns, at a clock
the test sets."""

import pytest

from app.core import totp
from app.modules.identity import twofactor
from tests.conftest import PASSWORD, register

API = "/api/v1"
T0 = 1_900_000_005.0  # a fixed moment, 5 s into a time step


@pytest.fixture()
def clock(monkeypatch):
    now = {"t": T0}
    monkeypatch.setattr(twofactor, "clock", lambda: now["t"])
    return now


def _on(client, headers, clock):
    """Turn two-factor sign-in on for the account; returns its key and recovery codes."""
    r = client.post(f"{API}/auth/two-factor/setup", headers=headers, json={"password": PASSWORD})
    assert r.status_code == 200, r.text
    secret = r.json()["secret"]
    r = client.post(f"{API}/auth/two-factor/enable", headers=headers, json={"code": totp.totp(secret, clock["t"])})
    assert r.status_code == 200, r.text
    return secret, r.json()["codes"]


def _password_step(client, email="owner@sahyadri.example", password=PASSWORD, **kw):
    return client.post(f"{API}/auth/login", data={"username": email, "password": password}, **kw)


def _code_step(client, challenge, code, **kw):
    return client.post(f"{API}/auth/login/two-factor", json={"challenge": challenge, "code": code}, **kw)


def test_set_up_and_sign_in_in_two_steps(client, owner, clock):
    me = client.get(f"{API}/auth/me", headers=owner).json()
    assert (me["two_factor"], me["recovery_codes_left"], me["two_factor_since"]) == (False, 0, None)
    assert client.post(f"{API}/auth/two-factor/setup", headers=owner, json={"password": "wrong-one-1"}).json()["error"]["details"][0]["field"] == "password"
    r = client.post(f"{API}/auth/two-factor/setup", headers=owner, json={"password": PASSWORD})
    setup = r.json()
    assert setup["uri"].startswith("otpauth://totp/CivilLabPro:owner@sahyadri.example?secret=" + setup["secret"]) and setup["qr_svg"].startswith("<svg")
    # not on until a code from the app is entered; a wrong one is refused
    assert client.get(f"{API}/auth/me", headers=owner).json()["two_factor"] is False
    bad = client.post(f"{API}/auth/two-factor/enable", headers=owner, json={"code": "000000"})
    assert bad.status_code == 422 and bad.json()["error"]["details"][0]["field"] == "code"
    r = client.post(f"{API}/auth/two-factor/enable", headers=owner, json={"code": totp.totp(setup["secret"], clock["t"])})
    codes = r.json()["codes"]
    assert len(codes) == 10 and all(len(c) == 11 for c in codes)
    me = client.get(f"{API}/auth/me", headers=owner).json()
    assert (me["two_factor"], me["recovery_codes_left"]) == (True, 10) and me["two_factor_since"]
    assert client.post(f"{API}/auth/two-factor/setup", headers=owner, json={"password": PASSWORD}).status_code == 409  # on already

    # the password alone gives a challenge, not tokens
    r = _password_step(client)
    assert r.status_code == 202 and r.json()["two_factor_required"] is True and r.json()["expires_in"] == 300
    assert "access_token" not in r.json()
    challenge = r.json()["challenge"]
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {challenge}"}).status_code == 401  # not an access token
    wrong = _code_step(client, challenge, "123456")
    assert wrong.status_code == 401 and wrong.json()["error"]["code"] == "unauthorized"
    clock["t"] += 30  # the code used to turn it on is spent; the next step's is not
    r = _code_step(client, challenge, totp.totp(setup["secret"], clock["t"]))
    assert r.status_code == 200 and r.json()["access_token"]
    again = _code_step(client, challenge, totp.totp(setup["secret"], clock["t"]))
    assert again.status_code == 401  # a code is used once
    clock["t"] += 30
    early = _code_step(client, challenge, totp.totp(setup["secret"], clock["t"] - 30))
    assert early.status_code == 401  # nor an older one after it

    # a recovery code signs in once, as typed with spaces or capitals
    r = _code_step(client, _password_step(client).json()["challenge"], codes[0].upper().replace("-", " "))
    assert r.status_code == 200
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get(f"{API}/auth/me", headers=headers).json()["recovery_codes_left"] == 9
    assert _code_step(client, _password_step(client).json()["challenge"], codes[0]).status_code == 401
    log = client.get(f"{API}/users/audit", headers=owner).json()
    assert [x["action"] for x in log][:2] == ["user.recovery_code_used", "user.two_factor_on"]
    assert "9 left" in log[0]["summary"] and not any(c in str(log) for c in codes)


def test_the_challenge_expires_and_cannot_be_forged(client, owner, clock, monkeypatch):
    from datetime import timedelta

    from app.core import security
    from app.core.database import utcnow

    secret, _ = _on(client, owner, clock)
    challenge = _password_step(client).json()["challenge"]
    clock["t"] += 30
    monkeypatch.setattr(security, "utcnow", lambda: utcnow() - timedelta(seconds=301))  # a challenge given five minutes ago and more
    stale = _password_step(client).json()["challenge"]
    monkeypatch.undo()
    monkeypatch.setattr(twofactor, "clock", lambda: clock["t"])
    r = _code_step(client, stale, totp.totp(secret, clock["t"]))
    assert r.status_code == 401 and r.json()["error"]["code"] == "sign_in_expired"
    assert _code_step(client, owner["Authorization"].removeprefix("Bearer "), totp.totp(secret, clock["t"])).json()["error"]["code"] == "sign_in_expired"
    assert _code_step(client, challenge[:-4] + "AAAA", totp.totp(secret, clock["t"])).json()["error"]["code"] == "sign_in_expired"
    assert _code_step(client, challenge, totp.totp(secret, clock["t"])).status_code == 200  # the challenge itself is good
    clock["t"] += 30
    # a password changed after the challenge was given ends it
    assert client.post(f"{API}/auth/change-password", headers=owner, json={"current_password": PASSWORD, "new_password": "Foundation2027"}).status_code == 204
    r = _code_step(client, challenge, totp.totp(secret, clock["t"]))
    assert r.status_code == 401 and r.json()["error"]["code"] == "sign_in_expired"


def test_wrong_codes_lock_the_account_and_the_right_password_does_not_reset_the_count(client, owner, clock):
    secret, _ = _on(client, owner, clock)
    clock["t"] += 30
    for _ in range(4):
        assert _code_step(client, _password_step(client).json()["challenge"], "111111").status_code == 401
    challenge = _password_step(client).json()["challenge"]  # the right password again: still four failures counted
    assert _code_step(client, challenge, "222222").status_code == 401  # the fifth: locked
    r = _code_step(client, challenge, totp.totp(secret, clock["t"]))
    assert r.status_code == 423 and "Too many failed attempts" in r.json()["error"]["message"]
    assert _password_step(client).status_code == 423


def test_the_address_limit_counts_wrong_codes(client, owner, clock):
    from app.main import app

    _on(client, owner, clock)
    challenge = _password_step(client).json()["challenge"]
    for _ in range(4):
        _code_step(client, challenge, "333333")
    key = ("sign-in", "testclient")
    assert app.state.auth_limiter._windows[key][1] == 4


def test_cookie_mode_sets_the_session_cookie_only_after_the_code(client, owner, clock):
    secret, _ = _on(client, owner, clock)
    clock["t"] += 30
    cookie = {"X-CLP-Session": "cookie"}
    r = _password_step(client, headers=cookie)
    assert r.status_code == 202 and "clp_refresh" not in r.cookies
    r = _code_step(client, r.json()["challenge"], totp.totp(secret, clock["t"]), headers=cookie)
    assert r.status_code == 200 and r.json()["refresh_token"] is None and "clp_refresh" in r.headers["set-cookie"]


def test_a_reset_link_still_asks_for_the_code(client, team, clock):
    engineer = next(u for u in client.get(f"{API}/users", headers=team["owner"]).json() if u["email"] == "engineer@sahyadri.example")
    secret, _ = _on(client, team["engineer"], clock)
    clock["t"] += 30
    link = client.post(f"{API}/users/{engineer['id']}/password-link", headers=team["owner"]).json()
    token = link["link"].split("#token=")[1]  # no mail server in the tests: the link is handed over
    r = client.post(f"{API}/auth/password-reset/confirm", json={"token": token, "password": "Foundation2027"})
    assert r.status_code == 202 and r.json()["two_factor_required"]  # the new password is set, the sign-in waits for the code
    assert _code_step(client, r.json()["challenge"], "555555").status_code == 401
    r = _code_step(client, r.json()["challenge"], totp.totp(secret, clock["t"]))
    assert r.status_code == 200
    assert _password_step(client, "engineer@sahyadri.example", "Foundation2027").status_code == 202


def test_new_recovery_codes_and_turning_it_off(client, owner, clock):
    secret, old = _on(client, owner, clock)
    assert client.post(f"{API}/auth/two-factor/recovery-codes", headers=owner, json={"password": "nope-nope-1"}).status_code == 422
    new = client.post(f"{API}/auth/two-factor/recovery-codes", headers=owner, json={"password": PASSWORD}).json()["codes"]
    assert len(new) == 10 and not set(new) & set(old)
    assert _code_step(client, _password_step(client).json()["challenge"], old[1]).status_code == 401  # the old ones stop working
    # off: the password and a code; a code alone, or the password alone, is not enough
    off = f"{API}/auth/two-factor/disable"
    assert client.post(off, headers=owner, json={"password": "nope-nope-1", "code": new[0]}).status_code == 422
    r = client.post(off, headers=owner, json={"password": PASSWORD, "code": "444444"})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "code"
    assert client.post(off, headers=owner, json={"password": PASSWORD, "code": new[0]}).status_code == 204
    me = client.get(f"{API}/auth/me", headers=owner).json()
    assert (me["two_factor"], me["recovery_codes_left"]) == (False, 0)
    assert _password_step(client).status_code == 200  # back to the password alone
    assert client.post(off, headers=owner, json={"password": PASSWORD, "code": new[1]}).status_code == 409
    actions = [x["action"] for x in client.get(f"{API}/users/audit", headers=owner).json()]
    assert actions[:3] == ["user.two_factor_off", "user.recovery_codes_renewed", "user.two_factor_on"]


def test_an_administrator_resets_a_lost_device(client, team, clock):
    users = {u["email"]: u for u in client.get(f"{API}/users", headers=team["owner"]).json()}
    engineer = users["engineer@sahyadri.example"]
    _on(client, team["engineer"], clock)
    assert {u["email"]: u["two_factor"] for u in client.get(f"{API}/users", headers=team["owner"]).json()}["engineer@sahyadri.example"] is True
    url = f"{API}/users/{engineer['id']}/two-factor/reset"
    assert client.post(url, headers=team["engineer"]).status_code == 403  # not an administrator
    other = register(client, "o@other.example", "Other", "Other Owner")
    assert client.post(url, headers=other).status_code == 404  # another organisation's user
    r = client.post(url, headers=team["admin"])
    assert r.status_code == 200 and r.json()["two_factor"] is False
    assert client.get(f"{API}/auth/me", headers=team["engineer"]).status_code == 200  # the access token runs out by itself
    assert _password_step(client, "engineer@sahyadri.example").status_code == 200  # the password alone again
    assert client.post(url, headers=team["admin"]).status_code == 409  # nothing to reset
    # only an owner resets an owner; nobody resets their own here
    owner_id = users["owner@sahyadri.example"]["id"]
    _on(client, team["owner"], clock)
    assert client.post(f"{API}/users/{owner_id}/two-factor/reset", headers=team["admin"]).status_code == 403
    assert client.post(f"{API}/users/{owner_id}/two-factor/reset", headers=team["owner"]).status_code == 409
    log = client.get(f"{API}/users/audit", headers=team["owner"]).json()
    assert any(x["action"] == "user.two_factor_reset" and "Engineer User" in x["summary"] for x in log)
