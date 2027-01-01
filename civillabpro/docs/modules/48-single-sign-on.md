# Module note: single sign-on with an OpenID Connect provider (IDN-013)

Built 24 December 2026; released in 0.13.0 on 1 January 2027. Before this, everyone signed in with a password kept by CivilLabPro, and an office that already keeps its people in Microsoft Entra ID (Microsoft 365), Google Workspace, Keycloak, Okta or a government directory had to keep a second set of passwords, and remember to deactivate here whoever left there. Now an organisation names its provider, and its people sign in there.

| Item | State |
|---|---|
| IDN-013 single sign-on (OpenID Connect) | done (24 December 2026), D92, migration 0016 |

## What a person sees

* **The owner** sets it up on **Organisation**, in the **Single sign-on** card:
  * the **redirect URI** to register at the provider (`<server>/api/v1/auth/sso/callback`), with a copy button;
  * the **provider**'s name as people know it, its **issuer** (the address the provider gives, such as `https://login.microsoftonline.com/<tenant>/v2.0`), the **client ID** and the **client secret** the provider gave when CivilLabPro was registered there (empty for a public client: PKCE alone);
  * the organisation's **email domains** (`sahyadri.in`), one per line;
  * whether to **make an account** for someone at those domains who has none, and the **role** it gets (a system role or one of the organisation's own; never the owner's);
  * **On**: the sign-in page offers single sign-on.
  * **Test the provider** reads its discovery document and keys and says what it found ("2 signing keys, sign-in at …"). Turning it on does the same first: a provider that cannot be read is not offered.
  * The secret is never shown again. The card says one is saved; typing a new one replaces it, and **Remove the saved secret** clears it.
* **The sign-in page** offers **Sign in with single sign-on** once any organisation on the server has it on. The person types their work email and **Continue** takes them to their organisation's provider, which signs them in (and asks whatever it asks: its own password, its own second factor). They come back signed in.
* **If it does not complete,** they come back to the sign-in page with the reason: cancelled at the provider; took too long or started in another browser; the provider could not be reached or answered wrongly; no email at the organisation's domains; the email not verified; no account here (and accounts are not made); deactivated; the account linked to another identity at the provider; single sign-on turned off.
* **The second factor stays.** An account with two-factor sign-in here, or in an organisation that requires it (IDN-018), is asked for its code after the provider (or sets it up), as after a password.
* **Users and roles** marks with **SSO** everyone who has signed in through the provider. An invited person who signs in this way has joined: they are no longer marked **Invited**.
* **Passwords still work.** A person who had one keeps it; someone whose account single sign-on made has none, and can ask for a reset link to set one.

## Rules

* **The flow** is OpenID Connect's authorization code flow with PKCE (OpenID Connect Core 1.0, section 3.1; RFC 7636):
  1. **Start** (`POST /auth/sso/start`, the email): its domain names the organisation whose provider signs it in. The browser gets a cookie (`clp_sso`, httpOnly, SameSite=Lax, only to `/api/v1/auth/sso`, ten minutes) holding a fresh state, nonce and PKCE verifier, signed with the server's key; and the provider's address, with the state, the nonce, the S256 challenge and the email as `login_hint`.
  2. **Callback** (`GET /auth/sso/callback`, from the provider): the state must equal the cookie's; the code is exchanged at the provider's token endpoint, server to server, for the ID token; the token is verified (below); the person is found (below). The browser is sent on (303) to the client's `/sso` with a ticket in the address's fragment, or back to `/login#sso_error=<code>`. The cookie is deleted either way.
  3. **Finish** (`POST /auth/sso/finish`, the ticket): good once, for two minutes. It gives the session, or the code step, or the set-up step, as a right password does.
  * The callback sets no session itself: it is a navigation from the provider's site, and the session's cookie is SameSite=Strict (IDN-012). The ticket travels in the fragment, which the browser does not send to the server or in a Referer, and the client drops it from the address at once.
* **The ID token** (OpenID Connect Core 1.0, section 3.1.3.7):
  * signed with **RS256** by a key in the provider's published set (`jwks_uri`), found by its `kid`; a token naming a key the set does not hold fetches the set again once (the provider rotated its keys). Any other algorithm, `none` included, is refused, and a key shorter than 2048 bits;
  * `iss` equal to the issuer configured; `aud` holding the client ID, and with more than one audience, `azp` the client ID; `exp` not past and `iat` not ahead, with two minutes allowed either way; `nonce` the sign-in's own; a `sub`.
* **The email** in the token must be at one of the organisation's domains and not marked unverified (`email_verified` false). A provider that does not send `email_verified` (Microsoft Entra ID does not) is taken at its word for the organisation's own domains.
* **The person** is found:
  1. by the provider's subject (`iss` and `sub`), once they have signed in before: so an address given to someone else later at the provider does not open the first person's account;
  2. else by the email, in the organisation: the account is linked to the subject now ("signed in with single sign-on for the first time", and ", accepting the invitation" for an invited person). An account already linked to another subject is refused;
  3. else, where the organisation makes accounts, a new one: the role chosen, the name from the token (`name`, else `given_name` and `family_name`, else the email's local part), no password ("joined through single sign-on as Design engineer").
  * An account in another organisation, at the same email or subject, is no account here. A deactivated account is refused.
* **The settings:**
  * the issuer is an `https` address with no query, fragment or password. A plain `http` address is taken only on the server's own machine (`localhost`, `127.0.0.1`) and only outside production, for trying a provider out;
  * the provider's discovery document must name the same issuer, and its endpoints must be `https` too;
  * at least one domain, at most 20, each an email domain, none where anyone can have an address (gmail.com, outlook.com, yahoo.co.in, rediffmail.com and others), and none another organisation on the server signs in with;
  * the role for new accounts must be the organisation's (a system role or its own), and not the owner's. A custom role single sign-on gives is not deleted while it does.
* **The server's requests** to the provider: ten seconds each, at most a megabyte read, no redirect followed. The discovery document and the keys are kept an hour.
* **The client authenticates** at the token endpoint with HTTP Basic (the default, RFC 6749 section 2.3.1), or in the form where the provider lists only `client_secret_post`, or not at all (a public client) where no secret is saved.
* **Audit trail:** `organization.sso_updated` ("Single sign-on with Sahyadri directory turned on for sahyadri.in; accounts made as Design engineer"; never the secret), `user.sso_linked`, `user.created` for an account made.
* **Logs** say why a sign-in was refused by its kind ("the ID token is expired", "could not be reached") and never carry the code, the token, the ticket, the email or the name (D47). The access log has no query strings.
* **Limits per address** (IDN-016): a refused start or finish counts with the failed sign-ins.

## API

| Route | Who |
|---|---|
| `GET /auth/options`: adds `single_sign_on`, some organisation has it on | anyone |
| `POST /auth/sso/start` `{email}`: `{url, provider_name}` and the state cookie; 404 where the domain has none | anyone |
| `GET /auth/sso/callback?code&state` (or `error`): 303 to `/sso#ticket=…` or `/login#sso_error=<code>` | the provider's redirect |
| `POST /auth/sso/finish` `{ticket}`: the tokens, or 202 with a two-factor challenge or set-up, as `/auth/login` | anyone |
| `GET /organization/sso`: `{redirect_uri, enabled, provider_name, issuer, client_id, client_secret_set, domains, create_accounts, default_role, updated_at}` | org:manage (the owner) |
| `PUT /organization/sso` `{enabled, provider_name, issuer, client_id, client_secret?, domains, create_accounts, default_role}`: `client_secret` left out keeps the saved one, empty clears it | org:manage |
| `POST /organization/sso/test` `{issuer}`: `{issuer, authorization_endpoint, token_endpoint, jwks_uri, signing_keys, pkce}` | org:manage |

Users carry `single_sign_on`. A ticket is not a password link: `/auth/password-reset/check` and `/confirm` refuse it.

## Decisions

* **D92: single sign-on stands in for the password, not for a second factor set up here; RS256 is verified with the standard library; the provider is trusted for the organisation's own domains alone.**
  * The organisation's two-factor rule (IDN-018) and a person's own two-factor sign-in (IDN-015) still apply after the provider. A provider's own second factor is the provider's affair; an owner who relies on it leaves the rule off.
  * OpenID Connect requires every provider to sign ID tokens with RS256 (Core 1.0, section 15.1). Verifying it is one modular exponentiation and a comparison with the padded digest (RFC 8017, section 8.2.2), so it is written out in `core/jws.py`, as `core/totp.py` is, rather than adding a cryptography package to the server and the desktop bundle. It is tested against RFC 7515's own example and, in the walkthrough, against tokens signed by Node's RSA.
  * The domains decide which organisation signs a person in, and a domain belongs to one organisation on the server. An email at a domain anyone can use is never trusted, so single sign-on cannot open an account for an address its provider does not own.
  * The provider's subject, not the email, is the identity after the first sign-in.
  * The state, the nonce and the verifier live in a signed cookie, not a table: nothing to clean up, and a sign-in ties to the browser that began it.
* **Not built:** a mode with no password sign-in for the organisation (passwords keep working, as a way in when the provider is down); signing out at the provider (single logout); groups or roles taken from the provider's claims; SAML; providers that sign only with ES256 or EdDSA; the desktop app (its window opens other sites in the system browser, and its server is for one person on one machine).

## Setting up a provider

* **Microsoft Entra ID:** register a web application with the redirect URI; the issuer is `https://login.microsoftonline.com/<tenant id>/v2.0` (the tenant's own, not `common`, whose discovery document names no single issuer and is refused); add a client secret. Accounts in the tenant only.
* **Google Workspace:** an OAuth client of type web application with the redirect URI; the issuer is `https://accounts.google.com`. Set the consent screen's user type to **Internal**, so only the Workspace's accounts sign in: otherwise a personal Google account made with a work address could.
* **Keycloak:** a confidential OpenID Connect client in the realm, standard flow on, the redirect URI as a valid redirect URI; the issuer is `https://<host>/realms/<realm>`.
* **Okta:** an OIDC web application with the redirect URI as a sign-in redirect URI; the issuer is `https://<org>.okta.com` (or the authorization server's).

## How it is built

* `backend/app/core/jws.py`: pure standard library. Base64url, a compact JWS parsed, RSASSA-PKCS1-v1_5 with SHA-256 verified (and signed, for tests), an RSA key from its JWK form (at least 2048 bits), a key chosen from a set by `kid`, PKCE's verifier and S256 challenge.
* `identity/domain/sso.py`: pure. The public domains, `issuer_problem`, `settings_problems`, `claims_problem`, `email_problem`, `subject_key`, `display_name`, and the reasons by code (`ERRORS`).
* `identity/oidc.py`: the requests (`_fetch`: no redirect, ten seconds, a megabyte, past any proxy for this machine), `discover` (cached, its issuer checked), `keys`, `summary` (the test), `authorization_url`, the code exchanged (`_exchange`) and `sign_in` (the token verified, the keys fetched again once for an unknown `kid`).
* `identity/sso.py`: the settings (`settings_out`, `save`, `test`), `start`, `callback` (never raises: every refusal is a code), `_account` (subject, email, or a new account), `finish` (the ticket for the session or the second factor's step).
* `core/security.py`: `create_sso_state` and `decode_sso_state` (typ `sso_state`, refused as any other token, as they are as it).
* `identity/models.py`: `SsoConfig` (`sso_configs`, one per organisation); `User.sso_subject` (unique), `single_sign_on`; `User.invited` is false once they have signed in this way. A ticket is a `password_links` row with purpose `sso`, and `links._live` takes only invitations and resets.
* `identity/roles.py`: `assignment_for` (a role key in an organisation, used by `resolve` and by single sign-on); `delete_role` refuses the role single sign-on gives.
* `core/ratelimit.py`: start and finish counted with the sign-ins.
* Migration `0016_sso.py`: `sso_configs`; `users.sso_subject` with its unique constraint.
* Client:
  * `pages/LoginPage.tsx`: the single sign-on mode, and the reason a sign-in came back (read from the fragment once, then dropped);
  * `pages/SsoPage.tsx`: `/sso`, the ticket exchanged once, the code or set-up step after it;
  * `components/SingleSignOn.tsx`: the owner's card; `lib/sso.ts`: the reasons, the fragment read, the domains parsed, what is sent (the secret only when it changes);
  * Users and roles: the **SSO** mark.

## Tests

* Unit `test_jws.py` (9): RFC 7515 A.2's RS256 example verified, and signed again byte for byte from the RFC's private exponent; a changed signature, input, length or exponent fails; `none`, HS256, RS512, `crit` and an unknown `kid` refused; keys and tokens out of shape refused; RFC 7636 Appendix B's S256 challenge.
* Unit `test_sso_rules.py`: the settings' problems, every claim's check with the clock's two minutes, the email and its verification, the name.
* Unit `test_oidc_fetch.py`: the requests against a real HTTP server on the machine: JSON read; a redirect, an error, an answer too large, not JSON or not an object refused by kind; the discovery document's issuer; http refused in production.
* API `test_sso.py` (25), with `tests/fake_oidc.py` answering in place of the network (it signs with RFC 7515's key and checks the code, the redirect URI, PKCE and the client's authentication as a provider does): the settings (owner only, the secret never returned and kept, the checks, a domain claimed by another organisation, the provider read before it is turned on); a member signed in and known by the subject after; another subject refused; accounts made with a custom role, and not without leave; an invited person joining; every claim refused; a forged signature, HS256 and `none`; keys rotated; the client's three ways of authenticating; the state tied to the browser; start for an organisation with it on only; deactivated and another organisation's accounts; the second factor still asked; the ticket good once and not a password link.
* No arithmetic of engineering, so no hand check.
* Client `singleSignOn.test.tsx` (10): the helpers; the sign-in page's mode and the provider's address gone to; not offered when no organisation has it; the reason said and dropped; the ticket exchanged once (under StrictMode) for the session; the code step; a spent ticket; the owner's card (the secret never shown, the provider tested, the role list without the owner, what is saved, the secret removed only when asked).
* The walkthrough runs a provider of its own in Node (discovery, a sign-in page, the token endpoint checking the secret, the redirect URI and PKCE, the keys), signing with Node's RSA. The owner sets up and tests single sign-on and saves it; a new engineer, Meera Shah, signs in through it and lands on the dashboard as a Design engineer, with no ticket left in the address and the state cookie gone; the owner sees her marked SSO.

## Limits

* One provider per organisation.
* Passwords keep working beside it: an organisation that wants its provider alone has its people not set one (accounts made by single sign-on have none), but nothing stops a reset link (a possible later item).
* Deactivating someone at the provider stops their next sign-in through it, not a session already open here (up to the refresh token's life) or their password, if they have one. Deactivate them here too.
* The server must reach the provider's endpoints (OPERATIONS.md).
