"""Request metrics kept in the server process and written in the Prometheus text format (version 0.0.4).

Kept here rather than taken from a client library: four series, no global registry (each application has its own, so
tests do not share counts), nothing more to bundle into the desktop build. The counts are per process; run one process
per scrape target (the container image does).

Routes are labelled by their template (``/api/v1/designs/{design_id}``), never by the path, and every request that
matched no route shares one label, so a scan of random URLs cannot grow the series without bound.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Iterable, Sequence

# Seconds. Calculations and reports take tens to hundreds of milliseconds; a PDF of a large design can take seconds.
BUCKETS: tuple[float, ...] = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
UNMATCHED = "unmatched"
_INF = 'le="+Inf"'


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _labels(names: Sequence[str], values: Sequence[str], extra: str = "") -> str:
    parts = [f'{n}="{_escape(v)}"' for n, v in zip(names, values, strict=True)]
    if extra:
        parts.append(extra)
    return "{" + ",".join(parts) + "}" if parts else ""


def _number(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else repr(float(v))


class Counter:
    def __init__(self, name: str, help_text: str, labels: Sequence[str] = ()) -> None:
        self.name, self.help, self.labels = name, help_text, tuple(labels)
        self._values: dict[tuple[str, ...], float] = {}
        self._lock = threading.Lock()

    def inc(self, *values: str, by: float = 1) -> None:
        if len(values) != len(self.labels):
            raise ValueError(f"{self.name} takes the labels {self.labels}")
        with self._lock:
            self._values[values] = self._values.get(values, 0) + by

    def value(self, *values: str) -> float:
        return self._values.get(values, 0)

    def lines(self) -> Iterable[str]:
        yield f"# HELP {self.name} {self.help}"
        yield f"# TYPE {self.name} counter"
        with self._lock:
            items = sorted(self._values.items())
        if not items and not self.labels:
            items = [((), 0)]
        for values, v in items:
            yield f"{self.name}{_labels(self.labels, values)} {_number(v)}"


class Gauge(Counter):
    def set(self, v: float, *values: str) -> None:
        with self._lock:
            self._values[values] = v

    def dec(self, *values: str) -> None:
        self.inc(*values, by=-1)

    def lines(self) -> Iterable[str]:
        head, kind, *rest = list(super().lines())
        return [head, kind.replace(" counter", " gauge"), *rest]


class Histogram:
    def __init__(self, name: str, help_text: str, labels: Sequence[str] = (), buckets: Sequence[float] = BUCKETS) -> None:
        self.name, self.help, self.labels, self.buckets = name, help_text, tuple(labels), tuple(sorted(buckets))
        self._series: dict[tuple[str, ...], list[float]] = {}  # per bucket (not cumulative), then the sum and the count
        self._lock = threading.Lock()

    def observe(self, v: float, *values: str) -> None:
        with self._lock:
            s = self._series.setdefault(values, [0.0] * (len(self.buckets) + 2))
            for i, b in enumerate(self.buckets):
                if v <= b:
                    s[i] += 1
                    break
            s[-2] += v
            s[-1] += 1

    def count(self, *values: str) -> float:
        s = self._series.get(values)
        return s[-1] if s else 0

    def lines(self) -> Iterable[str]:
        yield f"# HELP {self.name} {self.help}"
        yield f"# TYPE {self.name} histogram"
        with self._lock:
            items = sorted((k, list(v)) for k, v in self._series.items())
        for values, s in items:
            running = 0.0
            for b, n in zip(self.buckets, s, strict=False):
                running += n
                le = 'le="' + repr(float(b)) + '"'
                yield f"{self.name}_bucket{_labels(self.labels, values, le)} {_number(running)}"
            yield f"{self.name}_bucket{_labels(self.labels, values, _INF)} {_number(s[-1])}"
            yield f"{self.name}_sum{_labels(self.labels, values)} {_number(s[-2])}"
            yield f"{self.name}_count{_labels(self.labels, values)} {_number(s[-1])}"


class Metrics:
    """The application's series. One instance per application (``app.state.metrics``)."""

    def __init__(self) -> None:
        self.started = time.time()
        self.requests = Counter("clp_http_requests_total", "Requests answered, by method, route template and status code.", ("method", "route", "status"))
        self.duration = Histogram("clp_http_request_duration_seconds", "Time to answer a request, by method and route template.", ("method", "route"))
        self.in_progress = Gauge("clp_http_requests_in_progress", "Requests being answered now.")
        self.unhandled = Counter("clp_unhandled_errors_total", "Requests that failed with an unexpected server error (each one is in the log with its reference).")
        self.client_errors = Counter("clp_client_errors_total", "Errors the web client reported from a user's screen.")
        self.rate_limited = Counter("clp_auth_rate_limited_total", "Sign-in requests refused because their address reached a limit, by limit.", ("limit",))

    def observe(self, method: str, route: str, status: int, seconds: float) -> None:
        self.requests.inc(method, route, str(status))
        self.duration.observe(seconds, method, route)

    def render(self, version: str, database: str) -> str:
        out: list[str] = [
            "# HELP clp_build_info The running version and database engine (always 1).",
            "# TYPE clp_build_info gauge",
            f"clp_build_info{_labels(('version', 'database'), (version, database))} 1",
            "# HELP clp_process_start_time_seconds When this server process started, in seconds since 1970.",
            "# TYPE clp_process_start_time_seconds gauge",
            f"clp_process_start_time_seconds {_number(round(self.started, 3))}",
        ]
        for series in (self.requests, self.duration, self.in_progress, self.unhandled, self.client_errors, self.rate_limited):
            out.extend(series.lines())
        return "\n".join(out) + "\n"
