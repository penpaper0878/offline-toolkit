"""Per-address limits on the sign-in endpoints (IDN-016), beside the per-account lockout."""

import logging

import pytest
from fastapi.testclient import TestClient

from app.core import mail
from app.core.config import get_settings
from app.main import app
from tests.conftest import PASSWORD, register


class Clock:
    def __init__(self) -> None:
        self.t = 5000.0

    def __call__(self) -> float:
        return self.t


@pytest.fixture()
def clock(client, monkeypatch):
    c = Clock()
    monkeypatch.setattr(app.state.auth_limiter, "clock", c)
    return c


def _login(client, email, password=PASSWORD):
    return client.post("/api/v1/auth/login", data={"username": email, "password": password})


def test_an_address_that_fails_to_sign_in_twenty_times_waits_out_the_window(client, clock, owner, caplog):
    for i in range(20):  # guessing across accounts that do not exist: no account's lockout is reached
        assert _login(client, f"guess{i}@sahyadri.example").status_code == 401
        clock.t += 1
    caplog.set_level(logging.WARNING, logger="clp.security")
    r = _login(client, "owner@sahyadri.example")  # the right password too
    assert r.status_code == 429 and r.json()["error"]["code"] == "rate_limited"
    assert r.json()["error"]["message"] == "Too many failed sign-ins from this address. Try again in 15 minutes."
    assert r.headers["retry-after"] == str(900 - 20) and r.headers["x-request-id"]
    assert client.post("/api/v1/auth/password-reset/check", json={"token": "x" * 43}).status_code == 429  # a link counts with sign-in
    assert "testclient" not in caplog.text and "reached its limit of 20" in caplog.text  # no address in the log
    assert app.state.metrics.rate_limited.value("sign-in") >= 2

    other = TestClient(app, client=("10.0.0.9", 50000))  # another address is not held back
    assert _login(other, "owner@sahyadri.example").status_code == 200
    clock.t += 900
    assert _login(client, "owner@sahyadri.example").status_code == 200


def test_successful_sign_ins_and_refreshes_are_not_counted(client, clock, owner):
    for _ in range(30):  # an office behind one address, everyone signing in
        assert _login(client, "owner@sahyadri.example").status_code == 200
    for _ in range(25):  # expired sessions refreshing: not limited
        assert client.post("/api/v1/auth/refresh", json={"refresh_token": "u" * 43}).status_code == 401
    assert _login(client, "owner@sahyadri.example").status_code == 200


def test_the_lockout_still_guards_each_account(client, clock, owner):
    for _ in range(5):
        assert _login(client, "owner@sahyadri.example", "wrong").status_code == 401
    assert _login(client, "owner@sahyadri.example").status_code == 423  # locked, well before the address's limit


def test_reset_requests_and_registrations_are_counted_each_time(client, clock, owner, monkeypatch):
    monkeypatch.setattr(get_settings(), "smtp_host", "mail.sahyadri.example")
    monkeypatch.setattr(get_settings(), "smtp_from", "CivilLabPro OS <noreply@sahyadri.example>")
    monkeypatch.setattr(mail, "mailer", lambda: type("Box", (), {"send": lambda self, *a, **k: None})())
    for _ in range(5):
        assert client.post("/api/v1/auth/password-reset", json={"email": "owner@sahyadri.example"}).status_code == 202
    r = client.post("/api/v1/auth/password-reset", json={"email": "owner@sahyadri.example"})
    assert r.status_code == 429 and r.json()["error"]["message"].startswith("Too many password reset requests from this address.")
    for i in range(9):  # the owner's registration was the first of ten
        register(client, email=f"owner{i}@firm{i}.example", org=f"Firm {i}")
    r = client.post("/api/v1/auth/register", json={"organization_name": "One More", "full_name": "A B", "email": "a@b.example", "password": PASSWORD})
    assert r.status_code == 429 and "organisations registered" in r.json()["error"]["message"]
    assert _login(client, "owner@sahyadri.example").status_code == 200  # the limits are counted apart


def test_the_limits_can_be_turned_off(client, monkeypatch):
    monkeypatch.setenv("CLP_AUTH_RATE_LIMITS", "false")
    get_settings.cache_clear()
    try:
        from app.main import create_app

        with TestClient(create_app()) as c:
            for i in range(25):
                assert _login(c, f"guess{i}@sahyadri.example").status_code == 401
    finally:
        get_settings.cache_clear()
