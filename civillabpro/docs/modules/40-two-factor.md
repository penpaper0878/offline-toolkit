# Module note: two-factor sign-in (IDN-015)

Built 23 December 2026; released in 0.13.0 on 1 January 2027. Before this, a password alone signed in. Now each person may turn on two-factor sign-in: signing in then asks for the password and a six-digit code from an authenticator app on their phone (Google Authenticator, Microsoft Authenticator, FreeOTP, Authy or any other that takes standard time-based codes). A password that leaks, or is guessed, is no longer enough to sign in as them. The same change adds **Your account**, the first page where a person changes their own password.

| Item | State |
|---|---|
| IDN-015 two-factor authentication (TOTP) | done (23 December 2026) |
| IDN-018 an organisation's rule that everyone signs in with two factors | done (23 December 2026), D85, migration 0013 |

## What a person sees

* **Your account** (the account menu at the top right, or Ctrl K, "Your account") has two cards: **Two-factor sign-in** and **Password**.
* **Turning it on**: the password again, then a QR code and the key in groups of four. The person scans the code with the app, or types in the key, and enters the code the app shows. Two-factor sign-in is then on, and ten **recovery codes** are shown once, to download as a text file or copy. Each signs in once in place of a code if the phone is lost.
* **Signing in**: email and password as before; then a second page asks for the code. A recovery code works there too, with or without its dash, in any case. **Start again with your email and password** goes back. The second page lasts five minutes; after that it says the sign-in has expired and returns to the first.
* **A reset link** (IDN-014) for an account with two-factor sign-in sets the new password, then asks for the code before signing in. A reset link is no way round the second factor.
* **While it is on**, the card says since when and how many recovery codes are left, warning when three or fewer are. **New recovery codes** (the password again) makes ten more and ends the old ones. **Turn off** asks for the password and a code or a recovery code, so someone with an open session and the password but not the phone cannot take it away.
* **Changing the password** signs the person out everywhere, on this browser too; they sign in again with the new one. (The server already ended every session on a new password; the page now says so and goes to the sign-in page at once, rather than when the access token runs out.)
* **Users and roles** marks each person who has it on with a **Two-factor** chip. An owner or administrator can **reset** it for someone who has lost both the phone and the recovery codes: it is turned off, their sessions end, and they sign in with the password and can set it up again. Nobody resets their own (they turn it off on their account page), and only an owner resets an owner's.

## The organisation's rule (IDN-018)

* **Organisation** (the owner's page) has a card, **Sign-in**, with a switch: **Everyone signs in with two factors**. Off, each person chooses on their own account page, as above. On, nobody signs in with the password alone.
* **Turned on only by an owner who has two factors on**: the rule applies to them too, and turning it on otherwise would sign them out. The switch says so and stays off until they have.
* **Turning it on** asks to confirm, saying how many people have not set it up. Their sessions end at once (an access token still open runs out within its half hour); **Users and roles** marks each of them **Two-factor not set up**; the card counts them, then says when everyone has.
* **Signing in under the rule without two factors**: after the password, a page **Set up two-factor sign-in** shows the QR code and the key, and asks for a code from the app. The code turns it on, the ten recovery codes are shown once (download or copy), and **I have kept them: continue** goes in. Until then nobody is signed in. Fifteen minutes for the whole set-up, then back to the password. **Start again with your email and password** goes back too.
* **An invitation or a reset link** under the rule sets the password, then asks for the same set-up before signing in. A newcomer joins with two factors from the first sign-in.
* **Moving to a new phone** under the rule: **Turn off** on **Your account** (the password and a code, as before) signs the person out everywhere, this browser included, and the next sign-in sets it up again, on the new phone. An administrator's reset does the same for someone who has lost the phone and the codes.
* **Lifting the rule** (the switch off): two-factor sign-in is each person's choice again; those who have it keep it. A set-up begun under the rule ends: the person signs in again, as the account now asks.
* **Audit trail**: `organization.two_factor_required` (with how many have to set it up), `organization.two_factor_not_required`; a set-up at sign-in is `user.two_factor_on` "at sign-in, as the organisation requires"; turning off under the rule says the person was signed out.

## Rules

* **The codes** are RFC 6238's over RFC 4226: HMAC-SHA-1 over a 30-second time step from the Unix epoch, six digits, the parameters every authenticator app takes by default. The key is 160 random bits, shown in base32 (32 characters). The QR code holds the `otpauth://totp/CivilLabPro:<email>?secret=...&issuer=CivilLabPro&algorithm=SHA1&digits=6&period=30` address.
* **A code is taken for its own time step and one either side** (30 seconds of clock difference, or a code typed as it changes). **A step once used is not taken again**, for signing in or turning it off: a code seen over a shoulder cannot be used a second time. The step is marked used by a conditional update, so two requests with one code cannot both succeed.
* **Recovery codes** are ten codes of ten characters from 31 letters and digits with the look-alikes left out (no 0, o, 1, l, i), shown as `abcde-fghjk`. About 49 bits each. Only their SHA-256 digests are kept; each is removed when used, and the audit trail records it with how many are left.
* **Wrong codes count as failed sign-ins.** The account's lockout (five failures, 15 minutes) and the address's limit (20 failures in 15 minutes, IDN-016) both count them. The right password does not clear the count: it is cleared only when the whole sign-in succeeds, so a guesser who has the password cannot keep resetting it between guesses at the code.
* **The challenge** between the two steps is a signed token, apart from the access token (each is refused as the other): the user, a fingerprint of the password hash (a password changed in between ends it), and five minutes.
* **Asked again for the password**: turning it on, new recovery codes, and turning it off. A wrong password there counts against the account as at sign-in.
* **Audit trail**: `user.two_factor_on`, `user.two_factor_off`, `user.recovery_codes_renewed`, `user.recovery_code_used`, `user.two_factor_reset`. No code, key or recovery code is ever logged or audited.

## API

| Route | Who |
|---|---|
| `POST /auth/login`: 200 with the tokens, or **202** with `{two_factor_required, challenge, expires_in}` | anyone |
| `POST /auth/login/two-factor` `{challenge, code}`: the tokens (as a cookie with `X-CLP-Session: cookie`, IDN-012) | anyone (counted as a sign-in) |
| `POST /auth/password-reset/confirm`: 200 with the tokens, or 202 with a challenge | anyone with the link |
| `POST /auth/two-factor/setup` `{password}`: `{secret, uri, qr_svg}` | the person |
| `POST /auth/two-factor/enable` `{code}`: `{codes}` | the person |
| `POST /auth/two-factor/recovery-codes` `{password}`: `{codes}` | the person |
| `POST /auth/two-factor/disable` `{password, code}` | the person |
| `POST /users/{id}/two-factor/reset` | user:manage; an owner's only by an owner; not one's own |

| `POST /auth/login`, `POST /auth/password-reset/confirm`: **202** with `{two_factor_setup_required, challenge, expires_in}` where the organisation requires two factors and the account has none (IDN-018) | anyone |
| `POST /auth/login/two-factor/setup` `{challenge}`: `{secret, uri, qr_svg}`; again, a new key | anyone with the set-up challenge (counted as a sign-in where refused) |
| `POST /auth/login/two-factor/enable` `{challenge, code}`: the tokens and `codes` (as a cookie with `X-CLP-Session: cookie`) | anyone with the set-up challenge |
| `PATCH /organization` `{require_two_factor}` | the owner (org:manage), who has two factors on to turn it on |

`GET /auth/me` adds `two_factor`, `two_factor_since` and `recovery_codes_left`; `GET /users` adds `two_factor`; the organisation adds `require_two_factor`. A script that signs in with a password and reads `access_token` from a 200 keeps working for accounts without two-factor sign-in; for one with it, the 202 says what to send next.

## Decisions

* **D82: the key is kept in the database as the app keeps it, not encrypted.** No cipher library is among the dependencies, and a key derived from the server's signing secret would make a database backup useless on any other installation (every person with two-factor sign-in would be locked out after a restore elsewhere). A copy of the database already gives its holder every project; what the key adds is only the second factor, and the passwords are still hashed with Argon2id. OPERATIONS.md says to guard backups accordingly. To be revisited if a key-management service or a deploy secret store is added.
* **Optional, per person**, unless the organisation's owner makes it everyone's rule (IDN-018).
* **D85: the rule sets two factors up at sign-in, after the password.** The person who holds the password of an account that has not set them up gets to the set-up page: the same as any service that asks for two factors from a date. Before the rule, the password alone signed them in, so it adds nothing an attacker with the password did not have, and the audit trail records each set-up. A wrong code there is not counted against the account (the holder of the set-up has just been shown the key; nothing secret is being guessed), but it counts against the address. The rule ends the sessions of those without two factors at once, rather than waiting for them to sign in, so that no session goes on without a second factor; turning two factors off under the rule ends the person's sessions for the same reason, and is how a person moves to a new phone.
* **The QR code is drawn on the server** by ReportLab's QR encoder (already a dependency for the reports), as an SVG of the dark modules on white with the four-module quiet zone, so it scans on the dark theme. No new package on either side.

## How it is built

* `backend/app/core/totp.py`: pure (the standard library; the time is given): the key, HOTP, TOTP, the match within the window and after the last step, the otpauth address, recovery codes and their digest.
* `backend/app/modules/identity/qr.py`: the QR code's modules and the SVG. `twofactor.py`: set-up, turning on, the second step, recovery codes, turning off, the administrator's reset. `service.py`: the password step returns the challenge; the lockout's check and count are shared. `links.py`: a reset for an account with two-factor sign-in returns the challenge. `security.py`: the challenge token.
* Migration `0012_two_factor.py`: `users.totp_secret`, `totp_enabled_at`, `totp_last_step`, `totp_recovery`; every existing user starts with it off.
* IDN-018: migration `0013_two_factor_rule.py` (`organizations.require_two_factor`, off for every organisation); `service.second_step` (a code, a set-up or nothing, for the password step and the links), `_two_factor_rule`; `twofactor.begin_at_sign_in`, `finish_at_sign_in`; `security.create_challenge(..., "2fa_setup")`, fifteen minutes, refused as the code step's and as an access token; `components/TwoFactorSetUpStep.tsx`, `components/TwoFactorKey.tsx` (the key and the codes, shared with **Your account**); the **Sign-in** card on `OrganisationPage.tsx`; the chip on `UsersPage.tsx`.
* Client: `pages/AccountPage.tsx` (the two cards and the set-up dialog), `components/TwoFactorStep.tsx` (the code page, used by sign-in and by the reset link), `lib/twofactor.ts`; `LoginPage.tsx` and `SetPasswordPage.tsx` take the 202; `UsersPage.tsx` the chip and the reset; the account menu and the command palette open the page.

## Validation

* **Unit** (`tests/unit/test_totp.py`): HOTP against the ten values of RFC 4226 Appendix D; TOTP against the six SHA-1 values of RFC 6238 Appendix B, at eight digits and at six; the window (a step either side taken, two refused), replays (the same step, and an earlier step after a later one), codes as apps show them with a space; the key's length and base32 forms; the otpauth address parsed back; recovery codes' form, digest and alphabet; the QR code's size and its three finder patterns, and the SVG's quiet zone.
* **The QR code scans**: rendered by Chromium on the dark background and read with an independent decoder (zxing-cpp, used once for this check and not a dependency), it gives back the otpauth address exactly.
* **API** (`tests/api/test_two_factor.py`, 8 tests, the clock set by the test): set-up (a wrong password refused on its field, the address and QR code), turning on (a wrong code refused, ten codes, `me`), the 202 with no tokens, the challenge refused as an access token, a wrong code, the right one, the same code again, an older one after it; recovery codes once each (with spaces and capitals), the count and the audit trail with no code in it; the challenge expired, an access token or an altered challenge sent as one, a password changed in between; five wrong codes lock the account and the right password between them does not clear the count; the address's limit counts wrong codes; the cookie set only after the code; a reset link asking for the code; new recovery codes ending the old; turning off with the password and a code (each refused alone); the administrator's reset (another role, another organisation, an owner's, one's own, nothing to reset, sessions ended, the audit trail).
* **Client** (`pages/twoFactor.test.tsx`, 6 tests): the helpers; sign-in asking for the code after the password, a code checked before sending, a wrong one, the right one signing in; an expired challenge back to the password; a reset link asking for the code.
* **The rule** (`tests/api/test_two_factor_rule.py`, 7 tests): turned on by the owner only once they have two factors (an administrator refused, a null refused), the four other members' sessions ended and counted in the audit trail, once; another organisation untouched; the 202 for setting up, its challenge refused as an access token and at the code step and the code step's at the set-up; no code before the key; five wrong codes refused and not locking the account; a second key ending the first; the tokens and ten codes, the audit trail with no code or key; the challenge spent; the next sign-in asking for a code; cookie mode; a password changed in between; an invitation and a reset link setting it up; turning off and an administrator's reset signing out, the next sign-in setting up again; the rule lifted (the password alone again, a set-up begun ended, the owner's own two factors kept); the address limit counting refused set-up steps. Client (`pages/twoFactor.test.tsx`, 3 more): the key, a code checked before sending (a recovery code refused), a wrong one, the codes before going in; a set-up run out; an invitation setting it up.
* **Walkthrough**: the owner turns it on from **Your account**, the code worked out in the browser test from the key shown (RFC 6238 in a few lines of Node), keeps the ten recovery codes, signs out and in with the next step's code, then with a recovery code in capitals, sees the chip on **Users and roles** and nine codes left, and turns it off with the password and a second recovery code. Before turning it off (IDN-018), the owner turns on **Everyone signs in with two factors** (one person has not set it up), **Users and roles** marks the reviewer, the reviewer signs in in another browser and sets it up at sign-in (the code worked out from the key shown), keeps the codes and goes in; the card says everyone has it; the owner lifts the rule.
