"""The mail port's SMTP adapter and its settings (IDN-014), against a stand-in for smtplib."""

import smtplib

import pytest
from pydantic import ValidationError

from app.core import mail
from app.core.config import Settings


class FakeSMTP:
    """Records the conversation; ``fail_at`` names the step that raises."""

    calls: list[tuple] = []
    fail_at: str | None = None

    def __init__(self, host, port, timeout=None, context=None):
        FakeSMTP.calls.append(("connect", type(self).__name__, host, port, timeout, context is not None))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        FakeSMTP.calls.append(("quit",))

    def _step(self, name, *args):
        FakeSMTP.calls.append((name, *args))
        if FakeSMTP.fail_at == name:
            raise smtplib.SMTPAuthenticationError(535, b"5.7.8 credentials rejected")

    def starttls(self, context=None):
        self._step("starttls")

    def login(self, user, password):
        self._step("login", user, password)

    def send_message(self, msg):
        self._step("send", msg["From"], msg["To"], msg["Subject"], msg.get_content())


class FakeSMTPSSL(FakeSMTP):
    pass


@pytest.fixture()
def fake(monkeypatch):
    FakeSMTP.calls = []
    FakeSMTP.fail_at = None
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTPSSL)
    return FakeSMTP


def _settings(**kw):
    return Settings(_env_file=None, smtp_host="mail.example", smtp_from="CivilLabPro OS <noreply@example.com>", **kw)


def test_starttls_with_a_login(fake):
    s = _settings(smtp_username="clp", smtp_password="app-password")
    mail.SmtpMailer(s).send(mail.Mail("asha@example.com", "Reset your\npassword", "Choose a new password:\nhttps://x/set-password#token=abc\n"))
    assert fake.calls == [
        ("connect", "FakeSMTP", "mail.example", 587, mail.TIMEOUT, False),
        ("starttls",),
        ("login", "clp", "app-password"),
        ("send", "CivilLabPro OS <noreply@example.com>", "asha@example.com", "Reset your password",
         "Choose a new password:\nhttps://x/set-password#token=abc\n"),
        ("quit",),
    ]


def test_implicit_tls_and_no_login(fake):
    mail.SmtpMailer(_settings(smtp_security="ssl", smtp_port=465)).send(mail.Mail("a@example.com", "S", "T"))
    assert [c[0] for c in fake.calls] == ["connect", "send", "quit"]
    assert fake.calls[0][1:4] == ("FakeSMTPSSL", "mail.example", 465) and fake.calls[0][5] is True


def test_a_refusal_is_a_mail_error_and_the_log_holds_no_address(fake, caplog):
    fake.fail_at = "login"
    with pytest.raises(mail.MailError):
        mail.SmtpMailer(_settings(smtp_username="clp")).send(mail.Mail("asha@example.com", "S", "T"))
    assert "credentials rejected" in caplog.text and "asha@example.com" not in caplog.text


def test_settings(monkeypatch):
    assert Settings(_env_file=None).mail_enabled is False
    assert Settings(_env_file=None, smtp_host="  ").mail_enabled is False
    assert _settings().mail_enabled is True
    with pytest.raises(ValidationError, match="CLP_SMTP_FROM must be set"):
        Settings(_env_file=None, smtp_host="mail.example")
    with pytest.raises(ValidationError, match="must start with http"):
        Settings(_env_file=None, public_url="clp.example.com")
    assert Settings(_env_file=None, public_url="https://clp.example.com/").public_url == "https://clp.example.com"
