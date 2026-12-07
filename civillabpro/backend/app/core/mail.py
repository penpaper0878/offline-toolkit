"""Outgoing mail (IDN-014): the port the application sends through, and its SMTP adapter.

Plain text only, one recipient per message. Configured by the ``CLP_SMTP_*`` settings; with no host there is no mailer, and
the callers fall back to showing a link to an administrator. A failure to send is a ``MailError`` for the caller to handle: mail
is never the only way to finish what it carries.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

from app.core.config import Settings, get_settings

log = logging.getLogger("clp.mail")
TIMEOUT = 15  # seconds, for each step of the conversation with the server


@dataclass(frozen=True)
class Mail:
    to: str
    subject: str
    text: str


class MailError(Exception):
    """The message could not be handed to the mail server."""


class Mailer(Protocol):
    def send(self, mail: Mail) -> None: ...


class SmtpMailer:
    def __init__(self, settings: Settings) -> None:
        self.s = settings

    def send(self, mail: Mail) -> None:
        s = self.s
        msg = EmailMessage()
        msg["From"] = s.smtp_from or ""
        msg["To"] = mail.to
        msg["Subject"] = " ".join(mail.subject.split())  # one line: no header can be injected through a name in it
        msg.set_content(mail.text)
        try:
            if s.smtp_security == "ssl":
                server: smtplib.SMTP = smtplib.SMTP_SSL(s.smtp_host or "", s.smtp_port, timeout=TIMEOUT, context=ssl.create_default_context())
            else:
                server = smtplib.SMTP(s.smtp_host or "", s.smtp_port, timeout=TIMEOUT)
            with server:
                if s.smtp_security == "starttls":
                    server.starttls(context=ssl.create_default_context())
                if s.smtp_username:
                    server.login(s.smtp_username, s.smtp_password or "")
                server.send_message(msg)
        except (smtplib.SMTPException, OSError) as e:
            # The recipient's address is personal data and stays out of the log (D47); the server's answer says what went wrong.
            log.warning("mail not sent: %s: %s", type(e).__name__, str(e)[:200])
            raise MailError(str(e)) from e


def mailer() -> Mailer | None:
    """The configured mailer, or None when no mail server is set (CLP_SMTP_HOST)."""
    s = get_settings()
    return SmtpMailer(s) if s.mail_enabled else None
