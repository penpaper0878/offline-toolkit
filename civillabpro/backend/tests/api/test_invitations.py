"""Invitations and password resets (IDN-014): one-time links that set a password, mailed where a mail server is set up and
otherwise handed to an administrator."""

import re
from datetime import timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core import mail
from app.core.config import get_settings
from app.core.database import get_engine, utcnow
from app.modules.identity.models import PasswordLink
from tests.conftest import PASSWORD, login, register

NEW_PASSWORD = "Foundation2027"
ENGINEER = {"full_name": "Meera Engineer", "email": "meera@sahyadri.example", "role": "engineer", "designation": "Design engineer"}


class Outbox:
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[mail.Mail] = []
        self.fail = fail

    def send(self, m: mail.Mail) -> None:
        if self.fail:
            raise mail.MailError("connection refused")
        self.sent.append(m)


@pytest.fixture()
def outbox(monkeypatch):
    """A mail server is set up; what it is given lands here."""
    box = Outbox()
    monkeypatch.setattr(get_settings(), "smtp_host", "mail.sahyadri.example")
    monkeypatch.setattr(get_settings(), "smtp_from", "CivilLabPro OS <noreply@sahyadri.example>")
    monkeypatch.setattr(mail, "mailer", lambda: box)
    return box


def _token(text: str) -> str:
    found = re.search(r"http://testserver/set-password#token=([\w-]+)", text)
    assert found, text
    return found.group(1)


def _join(client, token, password=NEW_PASSWORD, headers=None):
    return client.post("/api/v1/auth/password-reset/confirm", headers=headers or {}, json={"token": token, "password": password})


def test_an_invitation_is_mailed_and_its_link_sets_the_password(client, owner, outbox):
    r = client.post("/api/v1/users/invitations", headers=owner, json=ENGINEER)
    assert r.status_code == 201, r.text
    out = r.json()
    assert (out["sent"], out["link"], out["reason"], out["user"]["invited"], out["user"]["role"]) == (True, None, None, True, "engineer")
    [m] = outbox.sent
    assert m.to == "meera@sahyadri.example" and m.subject == "You are invited to Sahyadri Consultants on CivilLabPro OS"
    assert m.text.startswith("Asha Owner has invited you to Sahyadri Consultants on CivilLabPro OS, as design engineer.")
    token = _token(m.text)
    # not yet a member: no password works
    assert client.post("/api/v1/auth/login", data={"username": ENGINEER["email"], "password": ""}).status_code == 422
    assert client.post("/api/v1/auth/login", data={"username": ENGINEER["email"], "password": NEW_PASSWORD}).status_code == 401
    info = client.post("/api/v1/auth/password-reset/check", json={"token": token}).json()
    assert {k: info[k] for k in ("purpose", "email", "full_name", "organization")} == {
        "purpose": "invitation", "email": ENGINEER["email"], "full_name": "Meera Engineer", "organization": "Sahyadri Consultants"}
    assert _join(client, token, "short").status_code == 422
    r = _join(client, token)
    assert r.status_code == 200 and r.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).json()["email"] == ENGINEER["email"]
    assert login(client, ENGINEER["email"], NEW_PASSWORD)
    # used once
    assert _join(client, token).status_code == 404
    r = client.post("/api/v1/auth/password-reset/check", json={"token": token})
    assert r.status_code == 404 and r.json()["error"]["message"] == "This link has expired or has already been used. Ask for a new one."
    users = {u["email"]: u for u in client.get("/api/v1/users", headers=owner).json()}
    assert users[ENGINEER["email"]]["invited"] is False and users[ENGINEER["email"]]["last_login_at"]
    actions = [e["action"] for e in client.get("/api/v1/users/audit", headers=owner).json()]
    assert actions.index("user.joined") < actions.index("user.invited")


def test_without_a_mail_server_the_administrator_is_given_the_link(client, owner):
    r = client.post("/api/v1/users/invitations", headers=owner, json=ENGINEER)
    out = r.json()
    assert (out["sent"], out["reason"]) == (False, "No mail server is set up.")
    assert out["link"].startswith("http://testserver/set-password#token=")
    assert _join(client, _token(out["link"])).status_code == 200
    log = client.get("/api/v1/users/audit", headers=owner).json()
    assert any(e["summary"] == "Meera Engineer invited as Design engineer, the link handed over" for e in log)


def test_a_failed_mail_hands_the_link_over_too(client, owner, outbox):
    outbox.fail = True
    out = client.post("/api/v1/users/invitations", headers=owner, json=ENGINEER).json()
    assert (out["sent"], out["reason"]) == (False, "The email could not be sent.") and out["link"]


def test_links_follow_the_public_address(client, owner, monkeypatch):
    monkeypatch.setattr(get_settings(), "public_url", "https://clp.sahyadri.example")
    out = client.post("/api/v1/users/invitations", headers=owner, json=ENGINEER).json()
    assert out["link"].startswith("https://clp.sahyadri.example/set-password#token=")


def test_who_may_invite_and_whom(client, team):
    assert client.post("/api/v1/users/invitations", headers=team["engineer"], json=ENGINEER).status_code == 403
    assert client.post("/api/v1/users/invitations", headers=team["admin"], json={**ENGINEER, "role": "owner"}).status_code == 403
    assert client.post("/api/v1/users/invitations", headers=team["admin"], json={**ENGINEER, "email": "viewer@sahyadri.example"}).status_code == 409
    other = register(client, email="owner@other.example", org="Other Org", name="Other Owner")
    assert client.post("/api/v1/users/invitations", headers=other, json=ENGINEER).status_code == 201
    assert client.post("/api/v1/users/invitations", headers=team["admin"], json=ENGINEER).status_code == 409  # emails are unique everywhere


def test_a_person_asks_for_a_reset_link_and_the_answer_never_says_whether_the_account_exists(client, owner, outbox):
    old_refresh = client.post("/api/v1/auth/login", data={"username": "owner@sahyadri.example", "password": PASSWORD}).json()["refresh_token"]
    asked = client.post("/api/v1/auth/password-reset", json={"email": "Owner@Sahyadri.example"})
    nobody = client.post("/api/v1/auth/password-reset", json={"email": "nobody@sahyadri.example"})
    assert asked.status_code == nobody.status_code == 202
    assert asked.json()["message"] == "If Owner@sahyadri.example has an account, a link to reset its password is on its way. It works for 60 minutes."
    assert nobody.json()["message"].startswith("If nobody@sahyadri.example has an account")
    [m] = outbox.sent
    assert m.to == "owner@sahyadri.example" and m.subject == "Reset your CivilLabPro OS password"
    assert m.text.startswith("Someone, probably you, asked to reset the password of your account owner@sahyadri.example at Sahyadri Consultants.")
    # asking again at once mails nothing more
    assert client.post("/api/v1/auth/password-reset", json={"email": "owner@sahyadri.example"}).status_code == 202
    assert len(outbox.sent) == 1
    token = _token(m.text)
    assert client.post("/api/v1/auth/password-reset/check", json={"token": token}).json()["purpose"] == "reset"
    assert _join(client, token).status_code == 200
    assert client.post("/api/v1/auth/login", data={"username": "owner@sahyadri.example", "password": PASSWORD}).status_code == 401
    assert login(client, "owner@sahyadri.example", NEW_PASSWORD)
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh}).status_code == 401  # every session ended
    actions = [e["action"] for e in client.get("/api/v1/users/audit", headers=login(client, "owner@sahyadri.example", NEW_PASSWORD)).json()]
    assert {"user.reset_requested", "user.password_reset"} <= set(actions)


def test_a_reset_link_clears_a_lockout_and_a_deactivated_account_gets_none(client, team, outbox):
    for _ in range(5):
        client.post("/api/v1/auth/login", data={"username": "engineer@sahyadri.example", "password": "wrong-password-1"})
    assert client.post("/api/v1/auth/login", data={"username": "engineer@sahyadri.example", "password": PASSWORD}).status_code == 423
    client.post("/api/v1/auth/password-reset", json={"email": "engineer@sahyadri.example"})
    assert _join(client, _token(outbox.sent[-1].text)).status_code == 200
    assert login(client, "engineer@sahyadri.example", NEW_PASSWORD)
    viewer = next(u["id"] for u in client.get("/api/v1/users", headers=team["owner"]).json() if u["role"] == "viewer")
    assert client.patch(f"/api/v1/users/{viewer}", headers=team["owner"], json={"is_active": False}).status_code == 200
    client.post("/api/v1/auth/password-reset", json={"email": "viewer@sahyadri.example"})
    assert len(outbox.sent) == 1


def test_without_a_mail_server_a_person_is_told_to_ask_an_administrator(client, owner):
    assert client.get("/api/v1/auth/options").json() == {"self_registration": True, "password_reset_by_mail": False, "single_sign_on": False}
    r = client.post("/api/v1/auth/password-reset", json={"email": "owner@sahyadri.example"})
    assert r.status_code == 409 and "Ask an administrator" in r.json()["error"]["message"]


def test_an_administrator_sends_a_reset_link_or_the_invitation_again(client, team):
    users = {u["email"].split("@")[0]: u["id"] for u in client.get("/api/v1/users", headers=team["owner"]).json()}
    r = client.post(f"/api/v1/users/{users['engineer']}/password-link", headers=team["admin"])
    assert r.status_code == 200 and r.json()["link"] and r.json()["sent"] is False
    assert client.post("/api/v1/auth/password-reset/check", json={"token": _token(r.json()["link"])}).json()["purpose"] == "reset"
    # a newer link ends the older one
    newer = client.post(f"/api/v1/users/{users['engineer']}/password-link", headers=team["admin"]).json()["link"]
    assert _join(client, _token(r.json()["link"])).status_code == 404
    assert _join(client, _token(newer)).status_code == 200
    # an owner's password is an owner's business; another organisation's users are not found; the role is checked
    assert client.post(f"/api/v1/users/{users['owner']}/password-link", headers=team["admin"]).status_code == 403
    assert client.post(f"/api/v1/users/{users['owner']}/password-link", headers=team["owner"]).status_code == 200
    assert client.post(f"/api/v1/users/{users['viewer']}/password-link", headers=team["engineer"]).status_code == 403
    other = register(client, email="owner@other.example", org="Other Org", name="Other Owner")
    assert client.post(f"/api/v1/users/{users['viewer']}/password-link", headers=other).status_code == 404
    assert client.patch(f"/api/v1/users/{users['viewer']}", headers=team["owner"], json={"is_active": False}).status_code == 200
    assert client.post(f"/api/v1/users/{users['viewer']}/password-link", headers=team["owner"]).status_code == 409
    # someone invited and not yet joined is sent the invitation again
    first = client.post("/api/v1/users/invitations", headers=team["admin"], json=ENGINEER).json()
    again = client.post(f"/api/v1/users/{first['user']['id']}/password-link", headers=team["admin"]).json()
    assert client.post("/api/v1/auth/password-reset/check", json={"token": _token(again["link"])}).json()["purpose"] == "invitation"
    assert _join(client, _token(first["link"])).status_code == 404
    actions = [e["action"] for e in client.get("/api/v1/users/audit", headers=team["owner"]).json()]
    assert {"user.reset_link_sent", "user.invitation_resent", "user.password_reset"} <= set(actions)


def test_a_link_expires(client, owner):
    out = client.post("/api/v1/users/invitations", headers=owner, json=ENGINEER).json()
    assert out["expires_at"] > (utcnow() + timedelta(days=6, hours=23)).isoformat()[:19]
    with Session(get_engine()) as db:
        db.execute(update(PasswordLink).values(expires_at=utcnow() - timedelta(seconds=1)))
        db.commit()
    assert _join(client, _token(out["link"])).status_code == 404


def test_the_link_signs_in_with_the_session_cookie_when_asked(client, owner):
    out = client.post("/api/v1/users/invitations", headers=owner, json=ENGINEER).json()
    r = _join(client, _token(out["link"]), headers={"X-CLP-Session": "cookie"})
    assert r.status_code == 200 and r.json()["refresh_token"] is None
    assert any(h.startswith("clp_refresh=") and "HttpOnly" in h for h in r.headers.get_list("set-cookie"))
