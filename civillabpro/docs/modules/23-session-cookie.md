# Module note: the refresh token in an httpOnly cookie (IDN-012)

Built 7 December 2026; released in 0.9.0 on 9 December 2026. The client no longer keeps the refresh token where its own script can read it. A script injected into the page could otherwise copy the token and keep a user's session for two weeks from anywhere.

| Item | State |
|---|---|
| IDN-012 refresh token in an httpOnly cookie for the web deployment | done (the desktop app uses it too) |

## What it does

* **Two modes, chosen by the client.**
  * **Cookie mode.** A client that sends `X-CLP-Session: cookie` to `register`, `login`, `refresh` or `logout` gets the refresh token as a cookie, with `refresh_token: null` in the body. Script cannot read the cookie.
  * **Body mode.** Without the header, the token travels in the body as before. Scripts, the API's own documentation page and the desktop smoke test are unchanged.
* **The cookie.** `clp_refresh`, with these attributes:
  * `HttpOnly`;
  * `SameSite=Strict`;
  * `Path=/api/v1/auth`, so it goes only to the auth endpoints and never with an ordinary request;
  * `Max-Age` of the refresh token's life (14 days);
  * `Secure` when the request came over HTTPS. Behind the container's proxy, uvicorn's `--proxy-headers` sets the scheme.
* **Rotation and theft.** Each refresh rotates the cookie. A cookie used twice ends every session of the user, exactly as a reused body token does.
* **Reading the cookie needs the header.** A refresh that carries the cookie but not the header is refused (401). This adds to SameSite, because a page on another origin cannot send the header: the preflight it forces is refused by CORS.
* **Signing out** revokes the cookie's token and removes the cookie. Signing out without a session is harmless.
* **The client** asks for cookie mode on every auth call.
  * It keeps only a hint in local storage, `clp.session` = 1, so that a reload knows to try to resume a session. A first visit therefore makes no refresh request that would fail.
  * A refused refresh clears the hint. A network failure keeps it, so the session resumes when the server is back.
* **Upgrading from 0.8.0.** A refresh token an earlier version left in local storage (`clp.refresh`) is sent once, in the body and in cookie mode. It comes back as the cookie and the stored copy is removed, so no one is signed out by the upgrade.
* **The desktop app** uses the same cookie. Its window loads the client from the bundled server's own origin, so this is ordinary same-origin use. Electron keeps cookies on disk in the default session, so the user stays signed in across restarts. Cookies ignore the port, so the session also survives the app picking another port, which a local-storage token did not.

## Deployment

The cookie session needs the client and the API on one origin, as every supported deployment has it:

* the single process serving the client (`CLP_STATIC_DIR`), as in the desktop app and the container;
* the compose file (`CLP_CORS_ORIGINS: '[]'`);
* the development server, whose Vite proxy forwards `/api`.

A client served from another origin would need credentialed CORS. Nothing ships that way; it is not set up and would be a decision to record.

## How it is built

* `identity/router.py`:
  * `_issue` sets the cookie and blanks the body's token in cookie mode;
  * `_token` takes the body's token, else, in cookie mode only, the cookie's;
  * `logout` removes the cookie.
  * The service layer is unchanged: it still issues, rotates and revokes tokens by value. `TokenPair.refresh_token` became optional.
* Client:
  * `stores/auth.ts` keeps `session` (the hint) instead of the token;
  * `api/client.ts` sends `X-CLP-Session: cookie` on `/auth/` paths and refreshes without a body, or with the stored token once;
  * `App.tsx` resumes when the hint is set, and the ribbon's sign out sends no token.

## Tests

* `tests/api/test_session_cookie.py` (6):
  * the cookie's attributes, the empty body, body mode unchanged;
  * rotation, and reuse ending every session;
  * the cookie ignored without the header;
  * sign out revoking and removing it;
  * the stored token moved into the cookie;
  * `Secure` over HTTPS, and the preflight from another origin refused.
* `tests/api/test_auth.py`: unchanged and passing (body mode).
* Client: `src/api/session.test.ts` (5). No request without a session; resuming sends no token and stores none; the legacy token is moved once; an ended session is forgotten and an interrupted one kept; only auth calls ask for the cookie.
* Browser walkthrough: before the reload step, it checks that the context holds `clp_refresh` as an httpOnly, `SameSite=Strict` cookie for `/api/v1/auth`, and that neither `document.cookie` nor local storage shows a token. The reload then resumes the session.
