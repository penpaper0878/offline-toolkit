# Module note: invitations and password reset (IDN-014)

Built 7 December 2026; released in 0.9.0 on 9 December 2026. Before this, an administrator added a person with a temporary password and told them what it was. A forgotten password had no way back except an administrator setting a new one. Now a person can be invited by a link and choose their own password, and a forgotten password can be reset by a link. Where a mail server is set up the links are mailed. Where there is none, as on the desktop, the administrator is given the link to hand over.

| Item | State |
|---|---|
| IDN-014 password reset by email; invitations | done |

## What it does

* **Invite a person** (Users and roles, **Invite user**).
  * The account is made with name, email, designation and role, but no password. It shows as **Invited** and "Not yet joined".
  * The invitation's link sets the password and signs the person in. The audit trail records `user.invited`, then `user.joined`.
  * An invitation works for 7 days.
  * Adding a person with a temporary password is still offered in the same dialog.
* **Send a link** (the envelope on a person's row).
  * Someone who has not joined is sent the invitation again. Anyone else is sent a reset link, which works for 60 minutes.
  * A newer link of the same kind ends the older one.
  * Owners and administrators (`user:manage`) send links; only an owner may send one to an owner, or invite an owner.
  * A deactivated account gets none.
* **Forgot your password?** on the sign-in page.
  * The person gives their email and is told: "If … has an account, a link to reset its password is on its way."
  * The answer is the same whether or not the account exists, and the mail goes after the answer, so its timing says nothing either.
  * One request in 2 minutes per account is mailed; the others are answered and dropped.
  * Without a mail server the page says to ask an owner or administrator for a link. It does not offer to mail one.
* **The set-password page** (`/set-password#token=…`).
  * It first asks the server what the link is for, and says so: "Join Sahyadri Consultants" with the person's name and email, or "Set a new password".
  * It then takes the new password twice and signs the person in, with the session cookie (IDN-012).
  * An expired or used link says so and points to where a new one comes from.
* **Setting a password** from a link:
  * ends every link of the user and every session;
  * clears a lockout from failed sign-ins;
  * is recorded as `user.joined` or `user.password_reset`.
* **No mail, or a failed mail.** The invite or send answers with the link and the reason ("No mail server is set up." or "The email could not be sent."). The dialog shows the link with a **Copy** button, the time it stops working, and a warning to give it only to that person.

## Security

* **Tokens.** 32 random bytes, kept only as a SHA-256 digest (`password_links`, migration 0010), as refresh tokens are.
* **The token travels in the URL fragment.** A browser never sends the fragment to a server, so the token is not in the access log of the server or a proxy, nor in a Referer header. The page reads it once and replaces the address, so it is not left in the history.
* **An invited account cannot sign in.** Its password hash is empty, and no password verifies against an empty hash.
* **Mail is plain text.** It holds the link, who sent it and when the link stops working. A failed send is logged as `clp.mail` with the server's error but without the address.
* **Who sees a handed-over link.** The administrator sees the link when it is handed over. An administrator can already set a person's password with a temporary one, so this gives them nothing new. The audit entry says the link was handed over.
* **Signing out drops loaded data.** When a session ends (sign-out, a refused refresh, or a link signing in another account on the same browser), the client drops everything the account had loaded. This also fixed an older gap: after a sign-out, the next person to sign in on the same tab could briefly see the previous profile.

## Settings

The mail port is `app/core/mail.py`: one `send(Mail)` method, an SMTP adapter on the standard library, and `None` when no host is set. It is configured by `CLP_SMTP_HOST`, `CLP_SMTP_PORT`, `CLP_SMTP_SECURITY`, `CLP_SMTP_USERNAME`, `CLP_SMTP_PASSWORD`, `CLP_SMTP_FROM` and `CLP_PUBLIC_URL` (see OPERATIONS.md). `GET /api/v1/auth/options` tells the sign-in page whether self-registration and mailed resets are on. The page hides **Create an organisation** when self-registration is off.

## How it is built

* Backend:
  * `identity/links.py`: making, mailing or handing over, checking and using links; the mail texts.
  * `identity/models.py`: `PasswordLink`, and `User.invited`.
  * `identity/router.py`, under `/auth`:
    * `GET /options`;
    * `POST /password-reset` (202);
    * `POST /password-reset/check`;
    * `POST /password-reset/confirm`, which issues tokens like sign-in and honours the cookie header.
  * `identity/router.py`, under `/users`: `POST /invitations` (201) and `POST /{id}/password-link`.
  * `UserOut.invited`.
* Client:
  * `pages/ForgotPasswordPage.tsx` and `pages/SetPasswordPage.tsx`, public routes beside `/login`;
  * `components/AuthLayout.tsx`, the brand panel the three public pages share;
  * `lib/links.ts`: the token, the administrator's message and the page's wording;
  * `pages/UsersPage.tsx`: the invite dialog, the hand-over dialog, the Invited chip and the send-link action;
  * `stores/auth.ts` `forgetOnSignOut`, wired to the query cache in `main.tsx`.

## Tests

* `tests/api/test_invitations.py` (11):
  * an invitation mailed, and its link joining;
  * the link handed over with no mail server and when the mail fails;
  * `CLP_PUBLIC_URL`;
  * who may invite whom;
  * the reset request's single answer and its throttle;
  * a lockout cleared, and no mail to a deactivated account;
  * no mailed reset without a mail server;
  * an administrator's links, including owners protected and another tenant's user not found;
  * expiry;
  * the cookie session from a link.
* `tests/unit/test_mail.py` (4): the SMTP adapter's STARTTLS and login, implicit TLS, a refusal as `MailError` with no address in the log, and the settings' checks.
* `tests/api/test_migrations.py`: the models and the migrations still agree (0010).
* Client: `src/pages/passwordLinks.test.tsx` (10):
  * the token from the fragment;
  * the administrator's message and the page's wording;
  * the password rule;
  * accepting an invitation end to end, with the token removed from the address;
  * an expired link;
  * no link;
  * the forgotten-password page with and without mail;
  * the cache dropped when a session ends but not on a refresh.
* Browser walkthrough:
  * The forgotten-password page with no mail server.
  * The reviewer is now invited, not given a temporary password. The owner reads the link from the hand-over dialog and sees the Invited chip.
  * The reviewer opens the link in a separate browser context. The token has left the address bar. They set a password and arrive signed in.
