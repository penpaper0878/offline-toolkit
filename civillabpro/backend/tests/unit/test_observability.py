"""The pieces of PLAT-019 on their own: the metrics text format, the log formatters, route templates and the settings."""

import io
import json
import logging
import re

import pytest
from pydantic import ValidationError
from starlette.routing import Route

from app.core import logs
from app.core.config import Settings
from app.core.metrics import Counter, Gauge, Histogram, Metrics
from app.core.telemetry import request_id, route_of


def test_counter_lines_and_label_escaping():
    c = Counter("clp_things_total", "Things.", ("name",))
    c.inc('a "quoted"\\name\nnext')
    c.inc("b", by=2)
    assert list(c.lines()) == [
        "# HELP clp_things_total Things.",
        "# TYPE clp_things_total counter",
        'clp_things_total{name="a \\"quoted\\"\\\\name\\nnext"} 1',
        'clp_things_total{name="b"} 2',
    ]
    with pytest.raises(ValueError):
        c.inc()


def test_an_unlabelled_counter_and_gauge_show_zero_before_anything_happens():
    assert list(Counter("clp_x_total", "X.").lines())[-1] == "clp_x_total 0"
    g = Gauge("clp_now", "Now.")
    assert list(g.lines())[1] == "# TYPE clp_now gauge"
    g.inc()
    g.inc()
    g.dec()
    assert list(g.lines())[-1] == "clp_now 1"
    g.set(7.5)
    assert list(g.lines())[-1] == "clp_now 7.5"


def test_histogram_buckets_are_cumulative():
    h = Histogram("clp_t_seconds", "T.", ("route",), buckets=(0.1, 1.0))
    for v in (0.05, 0.1, 0.5, 3.0):
        h.observe(v, "/r")
    assert list(h.lines())[2:] == [
        'clp_t_seconds_bucket{route="/r",le="0.1"} 2',  # a value on a bound is in that bucket
        'clp_t_seconds_bucket{route="/r",le="1.0"} 3',
        'clp_t_seconds_bucket{route="/r",le="+Inf"} 4',
        'clp_t_seconds_sum{route="/r"} 3.65',
        'clp_t_seconds_count{route="/r"} 4',
    ]
    assert h.count("/r") == 4 and h.count("/other") == 0


def test_the_exposition_is_well_formed():
    m = Metrics()
    m.observe("GET", "/api/v1/projects", 200, 0.012)
    text = m.render("0.8.0", "sqlite")
    assert text.endswith("\n")
    sample = re.compile(r'[a-z_]+(\{([a-z_]+="[^"]*",?)+\})? -?[0-9.e+-]+')
    for line in text.splitlines():
        assert line.startswith(("# HELP ", "# TYPE ")) or sample.fullmatch(line), line
    names = [line.split()[2] for line in text.splitlines() if line.startswith("# TYPE")]
    assert len(names) == len(set(names)) == 7


def _scope(path, route=None, headers=()):
    return {"type": "http", "path": path, "route": route, "headers": list(headers)}


def test_route_templates():
    assert route_of(_scope("/x")) == "unmatched"
    app_route = Route("/{path:path}", lambda r: None)
    assert route_of(_scope("/projects/abc", app_route)) == "/{path}"  # the application's own route: its template is whole
    included = Route("/designs/{design_id}/report.pdf", lambda r: None)  # as an included router's route knows itself
    assert route_of(_scope("/api/v1/designs/1f2e/report.pdf", included)) == "/api/v1/designs/{design_id}/report.pdf"
    assert route_of(_scope("/api/v1/organization", Route("/organization", lambda r: None))) == "/api/v1/organization"


def test_request_ids():
    assert re.fullmatch(r"[0-9a-f]{32}", request_id(_scope("/")))
    assert request_id(_scope("/", headers=[(b"x-request-id", b"lb-0001:abcd")])) == "lb-0001:abcd"
    assert request_id(_scope("/", headers=[(b"x-request-id", b"abc\nINFO forged line")])) != "abc\nINFO forged line"


def _record(msg="hello", fields=None, exc=False, level=logging.INFO):
    exc_info = None
    if exc:
        try:
            raise ValueError("bad value")
        except ValueError:
            import sys

            exc_info = sys.exc_info()
    r = logging.LogRecord("clp.test", level, __file__, 1, msg, (), exc_info)
    if fields is not None:
        r.fields = fields
    return r


def test_json_lines():
    ctx, token = logs.enter_request("req-0001-abcd")
    try:
        logs.bind_user("u-1", "o-1")
        r = _record("GET /x 200", {"status": 200, "user_id": ctx.user_id}, exc=True)
        logs.ContextFilter().filter(r)
    finally:
        logs.leave_request(token)
    out = json.loads(logs.JsonFormatter().format(r))
    assert out["message"] == "GET /x 200" and out["request_id"] == "req-0001-abcd" and out["status"] == 200 and out["user_id"] == "u-1"
    assert out["level"] == "INFO" and out["logger"] == "clp.test" and "ValueError: bad value" in out["error"]
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", out["time"])
    assert "\n" not in logs.JsonFormatter().format(r)  # one event, one line


def test_text_lines():
    r = _record("GET /x 200", {"user_id": "u-1", "org_id": "o-1", "route": "/x"})
    r.request_id = "req-0001-abcd"
    line = logs.TextFormatter().format(r)
    assert re.fullmatch(r"\S+Z INFO    clp\.test \[req-0001-abcd\] GET /x 200  user_id=u-1 org_id=o-1", line)
    assert "[" not in logs.TextFormatter().format(_record())  # outside a request there is no id


def test_binding_a_user_outside_a_request_does_nothing():
    logs.bind_user("u", "o")
    assert logs.current_request() is None


def test_configure_owns_the_application_and_uvicorn_loggers():
    stream = io.StringIO()
    try:
        logs.configure("INFO", "text", stream)
        logs.configure("INFO", "json", stream)  # again: replaced, not added
        for name in ("clp", "uvicorn"):
            assert [h.get_name() for h in logging.getLogger(name).handlers] == ["clp"]
        logging.getLogger("uvicorn.error").warning("Invalid HTTP request received.")  # uvicorn sets its own level (INFO when serving)
        assert json.loads(stream.getvalue())["message"] == "Invalid HTTP request received."
        assert logging.getLogger("uvicorn.access").handlers == [] and not logging.getLogger("uvicorn.access").propagate
    finally:
        logs.configure("WARNING", "text")


def test_settings():
    assert Settings(env="production", jwt_secret="x" * 40, database_url="postgresql://h/db").log_style == "json"
    assert Settings(env="development").log_style == "text"
    assert Settings(env="production", jwt_secret="x" * 40, database_url="postgresql://h/db", log_format="text").log_style == "text"
    assert Settings(log_level="debug").log_level == "DEBUG"
    assert Settings(metrics_token="  ").metrics_token is None
    assert Settings(metrics_token="t" * 32).metrics_token == "t" * 32
    with pytest.raises(ValidationError, match="at least 32 characters"):
        Settings(metrics_token="short")
    with pytest.raises(ValidationError):
        Settings(log_level="LOUD")
