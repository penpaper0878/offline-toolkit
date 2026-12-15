"""The server about itself: health, metrics for a monitoring system, and errors the web client reports from a screen."""

from __future__ import annotations

import hmac
import logging
from typing import Any

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import text

from app import __version__
from app.core.config import get_settings
from app.core.database import get_engine
from app.core.deps import current_user
from app.core.errors import NotFound, Unauthorized
from app.core.metrics import Metrics
from app.modules.identity.models import User

router = APIRouter(tags=["system"])
client_log = logging.getLogger("clp.client")
PROMETHEUS_TEXT = "text/plain; version=0.0.4; charset=utf-8"


@router.get("/health")
def health() -> dict[str, Any]:
    with get_engine().connect() as conn:
        conn.execute(text("SELECT 1"))
    settings = get_settings()
    return {"status": "ok", "version": __version__, "database": get_engine().dialect.name, "storage": settings.storage, "environment": settings.env}


@router.get("/metrics", include_in_schema=False)
def metrics(request: Request, authorization: str | None = Header(None)) -> PlainTextResponse:
    """Prometheus text. Off (not found) unless CLP_METRICS_TOKEN is set; then only for that bearer token."""
    expected = get_settings().metrics_token
    if not expected:
        raise NotFound("No such API endpoint.")
    scheme, _, given = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(given.strip().encode(), expected.encode()):
        raise Unauthorized("The metrics need the token set in CLP_METRICS_TOKEN.")
    registry: Metrics = request.app.state.metrics
    return PlainTextResponse(registry.render(__version__, get_engine().dialect.name), media_type=PROMETHEUS_TEXT)


class ClientError(BaseModel):
    """An error a screen could not recover from. Bounded, so a report cannot fill the log."""

    message: str = Field(min_length=1, max_length=500)
    stack: str = Field("", max_length=4000)
    component: str = Field("", max_length=2000, description="React's component stack: where in the screen it failed")
    screen: str = Field("", max_length=300, description="the client route, without its query string")
    version: str = Field("", max_length=40, description="the client build")


@router.post("/client-errors", status_code=204)
def client_error(report: ClientError, request: Request, user: User = Depends(current_user)) -> Response:
    """Written to the log (``clp.client``) with the user's and organisation's ids and counted in the metrics."""
    registry: Metrics = request.app.state.metrics
    registry.client_errors.inc()
    fields = {"screen": report.screen.split("?")[0], "client_version": report.version, "stack": report.stack, "component": report.component,
              "user_id": str(user.id), "org_id": str(user.org_id)}
    client_log.warning("Client error on %s: %s", fields["screen"] or "a screen", report.message, extra={"fields": fields})
    return Response(status_code=204)
