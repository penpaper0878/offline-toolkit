"""The server's log: one line per event, JSON on a server (for a log collector) or text (the desktop's log file, a terminal).

A line written while a request is being served carries that request's id, which is also the ``X-Request-ID`` header of
the response and the reference an error message gives the user, so a quoted reference finds its lines in the log.

Nothing personal is written: no request or response bodies, no query strings, no tokens, no client addresses; a user and
an organisation appear only as their ids.
"""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar, Token
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import IO, Any

HANDLER = "clp"
# The application's loggers and uvicorn's own (start-up, shutdown, protocol errors) go through the one handler.
OWNED = ("clp", "uvicorn")


@dataclass
class RequestContext:
    """What the log knows about the request being served. Mutable, so a dependency running in a worker thread (which
    sees a copy of the context variables) can still fill in the user."""

    request_id: str
    user_id: str | None = None
    org_id: str | None = None


_request: ContextVar[RequestContext | None] = ContextVar("clp_request", default=None)


def current_request() -> RequestContext | None:
    return _request.get()


def enter_request(request_id: str) -> tuple[RequestContext, Token[RequestContext | None]]:
    ctx = RequestContext(request_id)
    return ctx, _request.set(ctx)


def leave_request(token: Token[RequestContext | None]) -> None:
    _request.reset(token)


def bind_user(user_id: object, org_id: object) -> None:
    """Record who is making the current request (called once the access token is verified)."""
    ctx = _request.get()
    if ctx is not None:
        ctx.user_id, ctx.org_id = str(user_id), str(org_id)


def _timestamp(created: float) -> str:
    return datetime.fromtimestamp(created, UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class ContextFilter(logging.Filter):
    """Adds the current request's id to every record that does not already carry one."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not getattr(record, "request_id", None):
            ctx = _request.get()
            record.request_id = ctx.request_id if ctx else None
        return True


def _fields(record: logging.LogRecord) -> dict[str, Any]:
    fields = getattr(record, "fields", None)
    return dict(fields) if isinstance(fields, dict) else {}


class JsonFormatter(logging.Formatter):
    """One JSON object per line: time, level, logger, message, request_id, the record's fields, and the traceback."""

    def format(self, record: logging.LogRecord) -> str:
        out: dict[str, Any] = {"time": _timestamp(record.created), "level": record.levelname, "logger": record.name, "message": record.getMessage()}
        if getattr(record, "request_id", None):
            out["request_id"] = record.request_id
        for key, value in _fields(record).items():
            out.setdefault(key, value)
        if record.exc_info:
            out["error"] = self.formatException(record.exc_info)
        if record.stack_info:
            out["stack"] = self.formatStack(record.stack_info)
        return json.dumps(out, ensure_ascii=False, default=str)


class TextFormatter(logging.Formatter):
    """``2026-12-07T10:15:02.118Z INFO    clp.access [3f9c...] GET /api/v1/projects 200 4.2 ms  user_id=...``"""

    def format(self, record: logging.LogRecord) -> str:
        rid = getattr(record, "request_id", None)
        line = f"{_timestamp(record.created)} {record.levelname:<7} {record.name}{f' [{rid}]' if rid else ''} {record.getMessage()}"
        extras = {k: v for k, v in _fields(record).items() if k in ("user_id", "org_id")}
        if extras:
            line += "  " + " ".join(f"{k}={v}" for k, v in extras.items())
        if record.exc_info:
            line += "\n" + self.formatException(record.exc_info)
        if record.stack_info:
            line += "\n" + self.formatStack(record.stack_info)
        return line


def configure(level: str, fmt: str, stream: IO[str] | None = None) -> logging.Handler:
    """Send the application's and uvicorn's records to one handler on stderr. Safe to call again (it replaces the handler).

    uvicorn's own access log is switched off: the application writes its own (``clp.access``), which has the request id,
    the route and the user, and leaves out the query string and the client address.
    """
    handler = logging.StreamHandler(stream or sys.stderr)
    handler.set_name(HANDLER)
    handler.setFormatter(JsonFormatter() if fmt == "json" else TextFormatter())
    handler.addFilter(ContextFilter())
    for name in OWNED:
        logger = logging.getLogger(name)
        logger.handlers = [handler]
        logger.propagate = False
    logging.getLogger("clp").setLevel(level)
    access = logging.getLogger("uvicorn.access")
    access.handlers = []
    access.propagate = False
    return handler
