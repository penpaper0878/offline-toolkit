# Module note: request logging, metrics and error references (PLAT-019)

Built 7 December 2026; released in 0.9.0 on 9 December 2026. Every request gets an id and a line in the log. A server running in production can be scraped for metrics. An error nobody expected gives the user a reference that finds its traceback, and a screen that fails in the browser reports itself.

| Item | State |
|---|---|
| PLAT-019 structured request logging, metrics, error tracking | done |

## What it does

* **Request id.** Every response has an `X-Request-ID` header (exposed to the browser through CORS).
  * A well-formed id sent by a proxy in front is kept: 8 to 128 characters of letters, digits and `. _ : -`.
  * Anything else is replaced by a new random id, so a forged header cannot write a fake line into the log.
* **Access log** (`clp.access`), one line per request with:
  * the method, the route template (`/api/v1/designs/{design_id}`), the path, the status and the time taken;
  * the user's and organisation's ids, once the access token is verified.
  * Health checks and metrics scrapes are written only when they fail; they would otherwise fill the log.
* **What the log never holds:** request or response bodies, query strings, tokens, passwords, client addresses, names or emails. uvicorn's own access log is switched off because it writes the client address and the query string.
* **Format.**
  * JSON lines for a log collector (the default in production, so in the container).
  * Text for a file a person reads (the default otherwise; the desktop app asks for it).
  * uvicorn's start-up and protocol lines go through the same handler in the same format.
  * Set with `CLP_LOG_FORMAT` and `CLP_LOG_LEVEL`.
* **Unexpected errors.**
  * An exception no handler expected is written to `clp.error` at ERROR, with its traceback, route and path under the request id.
  * The user sees only `Something went wrong on the server. Quote reference <id> when you report it.` (code `internal_error`). The exception's text can hold data or internals, so it is never shown.
  * If the response had already started (a stream failing half-way), the error is logged and the connection dropped, as there is no way to send a second answer.
* **Metrics** at `GET /api/v1/metrics`, in the Prometheus text format.
  * Off (404) unless `CLP_METRICS_TOKEN` is set. It must be at least 32 characters, and only `Authorization: Bearer <token>` is answered.
  * Requests by method, route template and status, and a duration histogram by method and route.
  * Requests in progress, unexpected errors, errors reported by the client, the build (version and database) and the process start time.
  * Every request that matched no route shares the one label `unmatched`, so a scan of random URLs cannot grow the series.
* **Client errors.**
  * A screen that throws while rendering shows "This screen stopped working" with the message, **Try again** and **Reload**, instead of an empty window.
  * The shell keeps one such boundary per screen, so the sidebar stays usable and moving to another screen starts afresh; another wraps the whole app.
  * A signed-in user's error is sent to `POST /api/v1/client-errors`, also for errors outside rendering (an event handler, a promise nobody awaited). The report carries the message, the stack, the component stack, the screen's path without its query, and the client's version.
  * The server writes it to `clp.client` at WARNING with the user's and organisation's ids, and counts it.
  * The client sends each distinct error once, at most ten per page load. It leaves out the server's own error answers (they are in the server's log already), cancelled requests and the browser's ResizeObserver notice.

## How it is built

* `app/core/logs.py`:
  * the request context, a context variable holding a mutable record, so a dependency running in a worker thread can fill in the user;
  * the JSON and text formatters, and the filter that stamps the request id on every record;
  * `configure()`, which `create_app()` calls.
* `app/core/telemetry.py`: `RequestTelemetry`, plain ASGI middleware.
  * It does not buffer streamed responses, and its context variable covers the endpoint.
  * It is added before CORS, so it runs inside it and its error response reaches a browser on another origin.
  * It works out the route template from public route attributes. FastAPI 0.163 no longer copies an included router's routes into the application, so a route knows its path only below its router's prefix. The prefix is the leading part of the request path.
* `app/core/metrics.py`: counters, a gauge and a histogram, with the text format written out. No client library is used: there are a handful of series, no global registry (each application has its own, so tests do not share counts) and nothing more to bundle into the desktop build.
* `app/modules/system/router.py`: the health check (moved here from `main.py`), the metrics and the client error reports.
* `current_user` records the user's and organisation's ids in the request context.
* `alembic/env.py` keeps existing loggers when it reads `alembic.ini`. Before, a migration run in the same process (the tests) silently disabled the application's loggers.
* **Client:**
  * `src/lib/errors.ts` holds the report and the reporter (bounds, deduplication, limit, what is ignored);
  * `src/app/errorReporting.ts` holds the app's reporter and the window listeners;
  * `src/components/ErrorBoundary.tsx` is the boundary;
  * Vite defines `__CLP_VERSION__` from `package.json`.
* **Desktop:** the launcher asks for the text format. At each start it moves a log over 5 MB to `server.log.1`, replacing the previous one, so at most about 10 MB of log is kept.

## Decisions

D47: the server's log and metrics are its own and plain.

* The log is JSON or text on stderr and leaves shipping to whatever runs the process (Docker, systemd, a collector).
* The metrics are kept in the process and served only to a configured token.
* Error tracking is the log itself: the reference shown to the user is the request id, which finds the traceback.
* No external error service is called: the desktop app works offline, and nothing about a user's work leaves the installation unless the operator ships the log.
* Personal data is left out of the log by construction: ids, never names, emails, bodies, query strings or addresses.

## Tests

* **API, `tests/api/test_telemetry.py` (13 tests):**
  * the header on every response; an incoming id kept or replaced; the header readable from another origin;
  * the access line's fields, with a search term, a token and the client's address absent;
  * the route template against the path; health checks written only when they fail;
  * an unexpected error in a sync and an async endpoint: the reference, the hidden message, the traceback under the same id, and the count;
  * an error after the response started;
  * metrics off without a token, refused for a wrong one (or a user's access token), and the series and their labels;
  * client error reports logged with the user's ids and counted, needing a user, and bounded.
* **Unit, `tests/unit/test_observability.py` (11 tests):** the counter, gauge and histogram lines and label escaping; the whole exposition well-formed; route templates; request ids; the JSON and text lines; `configure()` owning the loggers; the settings.
* **Server process, `tests/api/test_serve.py`:** in production the log is JSON lines, uvicorn's included, and the access line carries the response's request id.
* **Desktop:** the text format in the server's environment; rotation of the log; the real server's lines in the log as text.
* **Client:** the report's bounds and contents, what is ignored, deduplication, the limit, signed-out and failing sends; the boundary's screen, report and recovery, and not claiming a report it did not send.
* **Browser walkthrough:** the API's answer to the registration carries a request id. Any error report from a screen, the owner's or the reviewer's, fails the run.
