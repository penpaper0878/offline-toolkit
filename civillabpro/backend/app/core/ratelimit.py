"""Per-address limits on the sign-in endpoints (IDN-016), beside the per-account lockout.

The lockout stops guessing one account's password; these limits stop one address guessing across many accounts, locking them
out one after another, flooding people with reset mail, or registering organisations in bulk. Each limit counts, per client
address, in a fixed window (15 minutes unless set):

* **sign-in failures**: a refused login or two-factor code (IDN-015), a refused step of setting it up at sign-in (IDN-018), or a refused use of an invitation or reset link. Successful ones are not counted, so an
  office behind one address signs in freely; 20 failures, then every such request from that address is refused until the
  window ends, the right password included. A token refresh is not limited: its token is long and random, past guessing, and
  an expired session refreshing from many tabs behind one address must not shut the office out;
* **reset requests**: 5 "Forgot your password?" requests, each one counted, as each may send mail;
* **registrations**: 10 new organisations, each one counted.

A refused request is answered 429 with ``Retry-After`` and never reaches the endpoint. The counts are kept in this process's
memory: they start again when the server restarts, and each server process keeps its own. Behind a proxy the address is the
one the proxy forwards, as far as the server is told to trust it (uvicorn's ``--forwarded-allow-ips``). Nothing here is logged
with the address.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import envelope
from app.core.metrics import Counter

log = logging.getLogger("clp.security")

PRUNE_EVERY_S = 60.0


class Limiter:
    """Counts per key in fixed windows. Run on the event loop only (the middleware is), so it needs no lock."""

    def __init__(self, window_s: float, clock: Callable[[], float] = time.monotonic, max_keys: int = 100_000) -> None:
        self.window_s = window_s
        self.clock = clock
        self.max_keys = max_keys
        self._windows: dict[tuple[str, str], list[float]] = {}  # key -> [start, count]
        self._pruned = 0.0

    def wait(self, key: tuple[str, str], limit: int) -> float:
        """Seconds until a request under this key is allowed again; 0 when it is allowed now."""
        now = self.clock()
        w = self._windows.get(key)
        if w is None or now >= w[0] + self.window_s or w[1] < limit:
            return 0.0
        return w[0] + self.window_s - now

    def hit(self, key: tuple[str, str]) -> None:
        now = self.clock()
        self._prune(now)
        w = self._windows.get(key)
        if w is None or now >= w[0] + self.window_s:
            self._windows[key] = [now, 1]
        else:
            w[1] += 1

    def reset(self) -> None:
        self._windows.clear()

    def __len__(self) -> int:
        return len(self._windows)

    def _prune(self, now: float) -> None:
        if now - self._pruned < PRUNE_EVERY_S and len(self._windows) < self.max_keys:
            return
        self._pruned = now
        self._windows = {k: w for k, w in self._windows.items() if now < w[0] + self.window_s}
        if len(self._windows) >= self.max_keys:  # a flood of addresses: keep the newest windows
            keep = sorted(self._windows.items(), key=lambda kv: kv[1][0])[-(self.max_keys // 2):]
            self._windows = dict(keep)


@dataclass(frozen=True)
class Rule:
    bucket: str  # requests of one bucket count together
    counts: Literal["failures", "attempts"]
    limit: int
    message: str


def auth_rules(prefix: str, failures: int, resets: int, registrations: int) -> dict[tuple[str, str], Rule]:
    """The sign-in endpoints and what each counts against."""
    sign_in = Rule("sign-in", "failures", failures, "Too many failed sign-ins from this address.")
    return {
        ("POST", f"{prefix}/auth/login"): sign_in,
        ("POST", f"{prefix}/auth/login/two-factor"): sign_in,
        ("POST", f"{prefix}/auth/login/two-factor/setup"): sign_in,
        ("POST", f"{prefix}/auth/login/two-factor/enable"): sign_in,
        ("POST", f"{prefix}/auth/password-reset/check"): sign_in,
        ("POST", f"{prefix}/auth/password-reset/confirm"): sign_in,
        ("POST", f"{prefix}/auth/sso/start"): sign_in,
        ("POST", f"{prefix}/auth/sso/finish"): sign_in,
        ("POST", f"{prefix}/auth/password-reset"): Rule("reset", "attempts", resets, "Too many password reset requests from this address."),
        ("POST", f"{prefix}/auth/register"): Rule("register", "attempts", registrations, "Too many organisations registered from this address."),
    }


def client_address(scope: Scope) -> str:
    client = scope.get("client")
    return str(client[0]) if client else "unknown"


def retry_text(seconds: float) -> str:
    minutes = max(1, math.ceil(seconds / 60))
    return f"Try again in {minutes} minute{'s' if minutes != 1 else ''}."


class AuthRateLimit:
    """Plain ASGI middleware: it reads the status of the answer to count failures, and must not buffer it."""

    def __init__(self, app: ASGIApp, limiter: Limiter, rules: dict[tuple[str, str], Rule], refused: Counter) -> None:
        self.app = app
        self.limiter = limiter
        self.rules = rules
        self.refused = refused

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        rule = self.rules.get((scope.get("method", ""), scope.get("path", ""))) if scope["type"] == "http" else None
        if rule is None:
            await self.app(scope, receive, send)
            return
        key = (rule.bucket, client_address(scope))
        wait = self.limiter.wait(key, rule.limit)
        if wait > 0:
            self.refused.inc(rule.bucket)
            log.warning("Refused a request to %s: the address reached its limit of %s", rule.bucket, rule.limit)
            response = JSONResponse(envelope("rate_limited", f"{rule.message} {retry_text(wait)}"), status_code=429,
                                    headers={"Retry-After": str(math.ceil(wait))})
            await response(scope, receive, send)
            return
        if rule.counts == "attempts":
            self.limiter.hit(key)
            await self.app(scope, receive, send)
            return
        status = 0

        async def watch(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, watch)
        finally:
            if 400 <= status < 500:
                self.limiter.hit(key)
