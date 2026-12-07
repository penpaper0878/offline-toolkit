"""Every request gets an id, a line in the access log and a place in the metrics; an unexpected error gets a reference.

The id is taken from a well-formed ``X-Request-ID`` header (a proxy in front may set one) or made here, and is returned
in the response's ``X-Request-ID``. An error that no handler expected is logged with its traceback under that id, and
the user is told only the id, as a reference to quote: never the error's text, which may hold data or internals.
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from typing import Any

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import envelope
from app.core.logs import RequestContext, enter_request, leave_request
from app.core.metrics import UNMATCHED, Metrics

HEADER = "X-Request-ID"
_INCOMING = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{7,127}")
# Polled by health checks, the desktop shell and a metrics scraper: logged only when they fail.
QUIET = frozenset({"/api/v1/health", "/api/v1/metrics"})
PATH_MAX = 200

access_log = logging.getLogger("clp.access")
error_log = logging.getLogger("clp.error")


def request_id(scope: Scope) -> str:
    for name, value in scope.get("headers", ()):
        if name == b"x-request-id":
            given = value.decode("latin-1")
            if _INCOMING.fullmatch(given):
                return given
            break
    return uuid.uuid4().hex


def route_of(scope: Scope) -> str:
    """The template of the route that answered (``/api/v1/designs/{design_id}``), or one label for no route at all."""
    route = scope.get("route")
    template = getattr(route, "path_format", None)
    if not isinstance(template, str) or not template:
        return UNMATCHED
    path: str = scope.get("path", "")
    regex = getattr(route, "path_regex", None)
    if regex is None or regex.match(path):
        return template  # a route of the application itself (or a mount): its template is the whole path
    # A route of an included router knows its path below the router's prefix only (FastAPI 0.163 no longer copies routes
    # into the application). The prefix is the leading part of the request path, as many segments as the template lacks.
    keep = path.rstrip("/").count("/") - template.rstrip("/").count("/")
    return ("/".join(path.split("/")[: keep + 1]) if keep > 0 else "") + template


def internal_error_message(rid: str) -> str:
    return f"Something went wrong on the server. Quote reference {rid} when you report it."


class RequestTelemetry:
    """Plain ASGI middleware (it must not buffer streamed responses, and the context variable must cover the endpoint)."""

    def __init__(self, app: ASGIApp, metrics: Metrics) -> None:
        self.app = app
        self.metrics = metrics

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        rid = request_id(scope)
        ctx, token = enter_request(rid)
        start = time.perf_counter()
        status, started = 500, False

        async def send_with_id(message: Message) -> None:
            nonlocal status, started
            if message["type"] == "http.response.start":
                started, status = True, message["status"]
                MutableHeaders(scope=message).append(HEADER, rid)
            await send(message)

        self.metrics.in_progress.inc()
        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            self.metrics.unhandled.inc()
            error_log.exception("Unexpected error in %s %s", scope["method"], route_of(scope), extra={"fields": self._fields(scope, ctx)})
            if started:  # the response is already on its way; the server closes the connection
                raise
            status = 500
            response = JSONResponse(envelope("internal_error", internal_error_message(rid)), status_code=500, headers={HEADER: rid})
            await response(scope, receive, send)
        finally:
            seconds = time.perf_counter() - start
            self.metrics.in_progress.dec()
            route = route_of(scope)
            self.metrics.observe(scope["method"], route, status, seconds)
            fields = {**self._fields(scope, ctx), "status": status, "duration_ms": round(seconds * 1000, 1)}
            level = logging.DEBUG if route in QUIET and status < 400 else logging.INFO
            access_log.log(level, "%s %s %s %.1f ms", scope["method"], fields["path"], status, seconds * 1000, extra={"fields": fields})
            leave_request(token)

    @staticmethod
    def _fields(scope: Scope, ctx: RequestContext) -> dict[str, Any]:
        path = scope.get("path", "")
        out: dict[str, Any] = {"method": scope["method"], "route": route_of(scope), "path": path[:PATH_MAX]}
        if ctx.user_id:
            out["user_id"], out["org_id"] = ctx.user_id, ctx.org_id
        return out
