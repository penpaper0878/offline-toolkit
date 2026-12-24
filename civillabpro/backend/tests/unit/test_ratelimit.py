"""The per-address counter behind the sign-in limits (IDN-016): fixed windows, waits, and memory kept bounded."""

from app.core.ratelimit import Limiter, auth_rules, retry_text


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def test_a_key_is_refused_from_its_limit_to_the_end_of_its_window():
    clock = Clock()
    lim = Limiter(900, clock)
    key = ("sign-in", "10.0.0.1")
    for _ in range(3):
        assert lim.wait(key, 3) == 0
        lim.hit(key)
        clock.t += 10
    assert lim.wait(key, 3) == 900 - 30  # the window opened with the first hit
    assert lim.wait(key, 4) == 0 and lim.wait(("sign-in", "10.0.0.2"), 3) == 0 and lim.wait(("reset", "10.0.0.1"), 3) == 0
    clock.t = 1000 + 900
    assert lim.wait(key, 3) == 0  # the window is over
    lim.hit(key)
    assert lim.wait(key, 1) == 900 and lim.wait(key, 2) == 0  # a new window, counted from one


def test_expired_windows_are_dropped_and_a_flood_of_addresses_is_bounded():
    clock = Clock()
    lim = Limiter(900, clock, max_keys=100)
    for i in range(10):
        lim.hit(("sign-in", f"a{i}"))
    clock.t += 901
    lim.hit(("sign-in", "b"))
    assert len(lim) == 1  # the ten expired windows went with the first hit after a minute
    for i in range(150):
        clock.t += 0.01
        lim.hit(("sign-in", f"c{i}"))
    assert len(lim) <= 100 and ("sign-in", "c149") in lim._windows  # the newest kept
    lim.reset()
    assert len(lim) == 0


def test_the_rules_and_the_answer():
    rules = auth_rules("/api/v1", 20, 5, 10)
    assert {path for _, path in rules} == {"/api/v1/auth/login", "/api/v1/auth/login/two-factor", "/api/v1/auth/login/two-factor/setup",
                                           "/api/v1/auth/login/two-factor/enable", "/api/v1/auth/password-reset/check",
                                           "/api/v1/auth/password-reset/confirm", "/api/v1/auth/password-reset", "/api/v1/auth/register",
                                           "/api/v1/auth/sso/start", "/api/v1/auth/sso/finish"}
    assert rules[("POST", "/api/v1/auth/login/two-factor")] is rules[("POST", "/api/v1/auth/login")]  # a wrong code is a failed sign-in (IDN-015)
    for step in ("setup", "enable"):  # and so is a refused step of setting two factors up at sign-in (IDN-018)
        assert rules[("POST", f"/api/v1/auth/login/two-factor/{step}")] is rules[("POST", "/api/v1/auth/login")]
    for step in ("start", "finish"):  # a single sign-on refused (IDN-013): a domain without it, a ticket spent or guessed
        assert rules[("POST", f"/api/v1/auth/sso/{step}")] is rules[("POST", "/api/v1/auth/login")]
    assert ("POST", "/api/v1/auth/refresh") not in rules  # a refresh token is past guessing
    login, link = rules[("POST", "/api/v1/auth/login")], rules[("POST", "/api/v1/auth/password-reset/confirm")]
    assert login is link and (login.bucket, login.counts, login.limit) == ("sign-in", "failures", 20)
    assert (rules[("POST", "/api/v1/auth/password-reset")].counts, rules[("POST", "/api/v1/auth/register")].limit) == ("attempts", 10)
    assert [retry_text(s) for s in (1, 60, 61, 899.5)] == ["Try again in 1 minute.", "Try again in 1 minute.", "Try again in 2 minutes.",
                                                           "Try again in 15 minutes."]
