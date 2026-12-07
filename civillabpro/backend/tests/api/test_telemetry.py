"""Request ids, the access log, error references, metrics and client error reports (PLAT-019)."""

import io
import json
import re

import pytest
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from app.core import logs
from app.core.config import get_settings
from app.main import create_app
from tests.conftest import register

TOKEN = "metrics-token-" + "0123456789abcdef" * 2
HEX32 = re.compile(r"[0-9a-f]{32}")


@pytest.fixture()
def log():
    """The log as JSON lines at INFO, read back by ``log()``; the quiet test setting is put back afterwards."""
    stream = io.StringIO()
    logs.configure("INFO", "json", stream)
    yield lambda: [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]
    logs.configure("WARNING", "text")


@pytest.fixture()
def metrics_on(monkeypatch):
    monkeypatch.setenv("CLP_METRICS_TOKEN", TOKEN)
    get_settings.cache_clear()
    yield {"Authorization": f"Bearer {TOKEN}"}
    get_settings.cache_clear()


@pytest.fixture()
def fresh(client):
    """An application of its own, so its metrics start at zero (the database is the ``client`` fixture's)."""
    with TestClient(create_app()) as c:
        yield c


@pytest.fixture()
def failing(client):
    """An application with three routes that fail in ways no handler expects."""
    app = create_app()

    @app.get("/api/v1/test/boom")
    def boom() -> None:
        raise RuntimeError("password=hunter2 in an internal message")

    @app.get("/api/v1/test/boom-async")
    async def boom_async() -> None:
        raise KeyError("internal")

    @app.get("/api/v1/test/half")
    def half() -> StreamingResponse:
        def body():
            yield b"first part"
            raise RuntimeError("failed while streaming")

        return StreamingResponse(body())

    with TestClient(app) as c:
        yield c, app


def _access(lines):
    return [line for line in lines if line["logger"] == "clp.access"]


def test_every_response_carries_a_request_id(client):
    a, b = client.get("/api/v1/health"), client.get("/api/v1/health")
    assert HEX32.fullmatch(a.headers["X-Request-ID"]) and a.headers["X-Request-ID"] != b.headers["X-Request-ID"]
    assert client.get("/api/v1/nowhere").headers["X-Request-ID"]  # an error response too


def test_a_well_formed_incoming_id_is_kept_and_anything_else_replaced(client):
    assert client.get("/api/v1/health", headers={"X-Request-ID": "edge-7f3a-0001"}).headers["X-Request-ID"] == "edge-7f3a-0001"
    for bad in ("short", "has space in it", "x" * 200, "-starts-with-a-dash", "quote\"inside1"):
        got = client.get("/api/v1/health", headers={"X-Request-ID": bad}).headers["X-Request-ID"]
        assert HEX32.fullmatch(got), bad


def test_a_browser_on_another_origin_can_read_the_request_id(client):
    r = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert "x-request-id" in r.headers["access-control-expose-headers"].lower()


def test_access_log_has_the_route_the_user_and_nothing_personal(client, log):
    owner = register(client)
    token = owner["Authorization"].removeprefix("Bearer ")
    r = client.get("/api/v1/projects?search=Secret%20Tower", headers=owner)
    me = client.get("/api/v1/auth/me", headers=owner).json()
    line = next(x for x in _access(log()) if x["path"] == "/api/v1/projects")
    assert line["request_id"] == r.headers["X-Request-ID"]
    assert line["method"] == "GET" and line["route"] == "/api/v1/projects" and line["status"] == 200
    assert line["user_id"] == me["id"] and line["org_id"] == me["organization"]["id"]
    assert isinstance(line["duration_ms"], float) and line["level"] == "INFO" and line["time"].endswith("Z")
    everything = json.dumps(log())
    assert "Secret" not in everything and token not in everything and "Structure2026" not in everything
    assert "testclient" not in everything  # the client's address is not written


def test_route_is_the_template_and_the_path_is_kept(client, log):
    owner = register(client)
    design = "0b7f0f6e-0000-4000-8000-000000000000"
    client.get(f"/api/v1/designs/{design}", headers=owner)
    line = next(x for x in _access(log()) if x["path"].startswith("/api/v1/designs/"))
    assert line["route"] == "/api/v1/designs/{design_id}" and line["path"] == f"/api/v1/designs/{design}" and line["status"] == 404


def test_health_checks_are_logged_only_when_they_fail(client, log):
    client.get("/api/v1/health")
    assert not [x for x in _access(log()) if x["route"] == "/api/v1/health"]
    client.delete("/api/v1/health")  # 405
    assert [x["status"] for x in _access(log()) if x["route"] == "/api/v1/health"] == [405]


def test_an_unexpected_error_gives_a_reference_and_logs_the_traceback(failing, log, metrics_on):
    c, _ = failing
    for path in ("/api/v1/test/boom", "/api/v1/test/boom-async"):
        r = c.get(path)
        rid = r.headers["X-Request-ID"]
        assert r.status_code == 500 and r.json()["error"]["code"] == "internal_error"
        assert r.json()["error"]["message"] == f"Something went wrong on the server. Quote reference {rid} when you report it."
        assert "hunter2" not in r.text and "internal" not in r.text.replace("internal_error", "")
        error = next(x for x in log() if x["logger"] == "clp.error" and x["request_id"] == rid)
        assert error["level"] == "ERROR" and error["route"] == path and "Traceback" in error["error"]
        assert next(x for x in _access(log()) if x["request_id"] == rid)["status"] == 500
    assert "clp_unhandled_errors_total 2" in c.get("/api/v1/metrics", headers=metrics_on).text


def test_an_error_after_the_response_started_is_logged_and_the_connection_dropped(failing, log):
    c, app = failing
    with pytest.raises(RuntimeError, match="failed while streaming"):
        c.get("/api/v1/test/half")
    assert app.state.metrics.unhandled.value() == 1
    assert [x for x in log() if x["logger"] == "clp.error" and x["route"] == "/api/v1/test/half"]


def test_metrics_are_off_until_a_token_is_set(client):
    r = client.get("/api/v1/metrics")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_metrics_need_the_token(client, metrics_on):
    for headers in ({}, {"Authorization": "Bearer wrong"}, {"Authorization": f"Basic {TOKEN}"}, {"Authorization": TOKEN}):
        r = client.get("/api/v1/metrics", headers=headers)
        assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer", headers
    owner = register(client)  # a user's access token is not the metrics token
    assert client.get("/api/v1/metrics", headers=owner).status_code == 401


def test_metrics_count_requests_by_route_template(fresh, metrics_on):
    client = fresh
    owner = register(client)
    for _ in range(3):
        client.get("/api/v1/projects", headers=owner)
    for n in range(5):  # a scan of random addresses shares one series
        client.get(f"/api/v1/no-such-thing-{n}")
    client.get("/api/v1/designs/0b7f0f6e-0000-4000-8000-000000000000", headers=owner)
    r = client.get("/api/v1/metrics", headers=metrics_on)
    assert r.status_code == 200 and r.headers["content-type"] == "text/plain; version=0.0.4; charset=utf-8"
    text = r.text
    assert 'clp_http_requests_total{method="GET",route="/api/v1/projects",status="200"} 3' in text
    assert 'clp_http_requests_total{method="GET",route="unmatched",status="404"} 5' in text
    assert 'clp_http_requests_total{method="GET",route="/api/v1/designs/{design_id}",status="404"} 1' in text
    assert 'clp_http_request_duration_seconds_count{method="GET",route="/api/v1/projects"} 3' in text
    assert 'clp_http_request_duration_seconds_bucket{method="GET",route="/api/v1/projects",le="+Inf"} 3' in text
    assert re.search(r'clp_build_info\{version="[0-9.]+",database="(sqlite|postgresql)"\} 1', text)
    assert "clp_http_requests_in_progress 1" in text  # the scrape itself
    assert "0b7f0f6e" not in text


def test_client_error_reports_are_logged_and_counted(fresh, log, metrics_on):
    client = fresh
    owner = register(client)
    me = client.get("/api/v1/auth/me", headers=owner).json()
    report = {"message": "Cannot read properties of undefined (reading 'spans')", "stack": "TypeError: ...\n at Beam (index-abc.js:1:2)",
              "component": "at Beam\n at DesignWorkspacePage", "screen": "/designs/abc?tab=report", "version": "0.8.0"}
    r = client.post("/api/v1/client-errors", headers=owner, json=report)
    assert r.status_code == 204
    line = next(x for x in log() if x["logger"] == "clp.client")
    assert line["level"] == "WARNING" and line["screen"] == "/designs/abc" and line["user_id"] == me["id"] and line["org_id"] == me["organization"]["id"]
    assert "reading 'spans'" in line["message"] and line["stack"].startswith("TypeError") and line["client_version"] == "0.8.0"
    assert "clp_client_errors_total 1" in client.get("/api/v1/metrics", headers=metrics_on).text


def test_client_error_reports_need_a_user_and_are_bounded(client):
    report = {"message": "x"}
    assert client.post("/api/v1/client-errors", json=report).status_code == 401
    owner = register(client)
    assert client.post("/api/v1/client-errors", headers=owner, json={"message": "x" * 501}).status_code == 422
    assert client.post("/api/v1/client-errors", headers=owner, json={"message": "x", "stack": "s" * 4001}).status_code == 422
    assert client.post("/api/v1/client-errors", headers=owner, json={"message": ""}).status_code == 422
