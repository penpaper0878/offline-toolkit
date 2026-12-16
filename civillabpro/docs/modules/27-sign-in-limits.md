# Module note: per-address limits on sign-in (IDN-016)

Built 15 December 2026; released in 0.11.0 on 16 December 2026. Before this, the only guard on sign-in was the account lockout: five failed sign-ins lock that account for 15 minutes. The lockout stops anyone guessing one account's password, but not one address guessing across many accounts. That one address can also lock accounts out one after another, flood people with reset mail, or register organisations in bulk. The server now also counts what each address does at the sign-in endpoints, and holds it back when it does too much.

| Item | State |
|---|---|
| IDN-016 rate limiting on the auth endpoints | done |

## What it does

Each limit counts per client address, in a fixed window of 15 minutes:

| Limit | What counts | How many |
|---|---|---|
| Failed sign-ins | a refused sign-in (wrong password, unknown email, locked or deactivated account), and a refused check or use of an invitation or reset link | 20 |
| Reset requests | every **Forgot your password?** request, as each may send mail | 5 |
| Registrations | every **Create an organisation** | 10 |

* **A refused request** is answered 429 and never reaches the endpoint. The message names the limit and the wait, for example "Too many failed sign-ins from this address. Try again in 12 minutes." It comes in the usual error envelope, with the code `rate_limited` and a `Retry-After` header in seconds. The sign-in, forgotten-password and set-password pages show the message as they show any other refusal.
* **Once an address reaches the failure limit**, every sign-in from it is refused until the window ends, the right password included. Otherwise a guesser would learn the right password from the one answer that differs.
* **Successful sign-ins are not counted.** An office whose people all reach the server from one address signs in freely; only their mistakes add up.
* **Token refreshes are not limited.** A refresh token is long and random, past guessing. An office whose sessions expire together, refreshing from many tabs behind one address, must not shut itself out.
* **The limits are counted apart.** Using up the reset requests does not stop a sign-in.
* **The account lockout still holds.** Five failed sign-ins lock that account, well before its address reaches 20.

## Where it runs

* **On a server** the limits are on by default. Each one is a setting, and `CLP_AUTH_RATE_LIMITS=false` turns them all off (see OPERATIONS.md, "Sign-in limits").
* **The desktop app turns them off.** Its server listens on 127.0.0.1 only, so every request comes from one address, and a limit per address would only count the one user against themselves.
* **The counts live in the server process's memory.** They start again when the server restarts, and each process keeps its own: with four worker processes, an address gets four times the limits. The container runs one process.
* **Behind a proxy**, the address is the one the proxy forwards in `X-Forwarded-For`, as far as uvicorn is told to believe it (`FORWARDED_ALLOW_IPS`). The image believes any peer (`*`), as it did before. That is right only when the proxy replaces the header with the address it sees and nothing but the proxy reaches the container's port. Otherwise a client could claim a new address with each request. OPERATIONS.md gives an nginx block and the setting. The setting is now in `deploy/docker-compose.yml` as `CLP_FORWARDED_ALLOW_IPS`.

## Security

* **No address in the log.** A refused request is logged once on `clp.security`, as "Refused a request to sign-in: the address reached its limit of 20". The access line it also gets carries the request id and the status 429, but never the address, as with every other line (ARCHITECTURE.md §7).
* **Metrics.** `clp_auth_rate_limited_total{limit}` counts refused requests by limit: `sign-in`, `reset` or `register`.
* **Bounded memory.** The counts are pruned of ended windows once a minute. A flood of addresses beyond 100,000 at once keeps the newest half, so an attacker with many addresses cannot grow the server's memory without end.
* **Why in the application and not only at the proxy.** The desktop and many small offices have no proxy, and a proxy cannot tell a failed sign-in from a successful one. Counting only failures lets an office behind one address work normally. A proxy limit on all requests (OPERATIONS.md gives one) can still be added in front.

## How it is built

* `app/core/ratelimit.py`:
  * `Limiter`: fixed windows per key, with a clock that tests replace;
  * `Rule` and `auth_rules`: which endpoint counts against which limit, failures or every attempt;
  * `AuthRateLimit`: a plain ASGI middleware. It refuses before the endpoint when the address is over the limit. Otherwise it passes the request on, reads the status of the answer and counts a 4xx as a failure. It does not buffer the answer.
* `app/main.py` adds it innermost, inside the request telemetry and CORS, so a refused request is still logged and counted, and has its request id and CORS headers.
* `app/core/config.py`: `CLP_AUTH_RATE_LIMITS`, `CLP_AUTH_RATE_WINDOW_MINUTES`, `CLP_AUTH_FAILURES_PER_ADDRESS`, `CLP_AUTH_RESETS_PER_ADDRESS`, `CLP_AUTH_REGISTRATIONS_PER_ADDRESS`.
* `app/core/metrics.py`: the counter.
* `Dockerfile`: uvicorn's trust list moved from the command line to `ENV FORWARDED_ALLOW_IPS=*`, so the compose file can set it. `desktop/launcher.js` sets `CLP_AUTH_RATE_LIMITS=false`.

## Tests

* `tests/unit/test_ratelimit.py` (3):
  * windows open, fill and end;
  * pruning, and the cap on keys;
  * the rules and the wait's wording.
* `tests/api/test_rate_limits.py` (5):
  * an address failing 20 times across accounts that do not exist is refused, the right password included, with the message, `Retry-After`, the request id and no address in the log; a link check counts with sign-in; another address is not held back; the window's end lets it in;
  * 30 successful sign-ins and 25 refused refreshes from one address are not held back;
  * the account lockout still comes first;
  * reset requests and registrations are counted each time, apart from sign-in;
  * the limits switched off.
* `tests/conftest.py` clears the counts before each test.
* `desktop/test/launcher.test.js` checks that the desktop's server runs without them.

## Not done

* **Counts shared between processes or servers.** These would need a shared store such as Redis or the database. For several servers, put a limit at the proxy as well.
* **A per-account limit on reset requests beyond the mail throttle.** One mail in 2 minutes per account (IDN-014) already holds that back.
