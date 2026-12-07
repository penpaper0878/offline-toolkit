# Operations: backup, restore, moving projects, logs, metrics and mail

What to keep, how to keep it, and how to bring it back, for each way CivilLabPro OS runs; and how to see what the server is doing.

## What holds your data

| Installation | Data | Where |
|---|---|---|
| Desktop app | one SQLite file, with its write-ahead log | `civillabpro.db` (and `-wal`, `-shm`) in the data folder: Windows `%APPDATA%\CivilLabPro OS`, Linux `~/.config/CivilLabPro OS` |
| Small server, single process | one SQLite file | the path in `CLP_DATABASE_URL` |
| Server | PostgreSQL 16 | the database in `CLP_DATABASE_URL` |

The signing key (`CLP_JWT_SECRET`; on the desktop, `secret.key` in the data folder) only signs sessions. Losing it signs everyone out and loses no data.

## Back up

**Desktop app or a single-organisation SQLite server.**

1. The organisation's owner opens **Data and backup** (sidebar; on the desktop also File, Back up data) and chooses **Download a backup**.
2. The server writes a consistent copy with SQLite's `VACUUM INTO` while it keeps running, and the browser saves it as `civillabpro-backup-<date>.db`.
3. Keep copies somewhere other than the computer they came from.

The button refuses a database that holds more than one organisation, so that no owner can download another tenant's data. Such a server is backed up as a whole at the server.

**SQLite server, by hand.** Stop the service and copy the file with its `-wal` and `-shm` files. Or, with it running, run `sqlite3 <file> "VACUUM INTO '<backup>.db'"`.

**PostgreSQL server.**

```bash
pg_dump --format=custom --file=civillabpro-$(date +%F).dump "$DATABASE_URL"
```

Schedule it (cron, or the platform's own backups) and keep the dumps off the server.

## Restore

**Desktop app.**

1. Choose File, **Restore from backup**, and pick a `.db` backup.
2. The app stops its server, keeps the current data in the data folder as `civillabpro.before-restore-<date>.db`, puts the backup in its place and starts again.
3. A backup from an older version is brought up to date by the migrations on start. If the backup cannot be opened, the previous data is put back and the app says so.
4. Sign in again afterwards.

To undo a restore, restore the kept `before-restore` file the same way.

**SQLite server.** Stop the service, replace the file (and remove its `-wal` and `-shm`), then start it. `python -m app.serve` migrates before serving.

**PostgreSQL server.**

```bash
pg_restore --clean --if-exists --no-owner --dbname="$DATABASE_URL" civillabpro-2026-11-20.dump
alembic upgrade head        # if the dump is from an older version
```

## Move a project between installations

From desktop to the office server, between colleagues, or from one organisation to another:

1. On the project's page choose **Export project**. That saves one `.clp.json` file with the project, every design, each design's revision history and its review record, and the project's estimates with their measurement books and bills.
2. On the other installation choose **Import project** (on the Projects page, or on Data and backup) and pick the file.

The import:

* creates a new project in your organisation;
* brings the designs in as they were calculated, with the engine version that made them, and does not recalculate them (a revision recalculates as usual);
* brings the estimates in as drafts or issued as they were, each with its measurement book (entries recorded or checked as they were) and its bills (drafts and passed bills as they were, each entry still marked with the bill that paid it), their quantities still linked to the same designs (now the imported ones); schedules of rates and rate analyses are the organisation's, not the project's, and do not travel (an estimate keeps its rates);
* reads files of format version 1 (before estimates), 2 and 3 (from 0.9.0: a superseded revision names who approved it);
* gives the project a suffixed job number (`-2`, `-3`) if its own is already in use, and says so;
* opens the project to the whole organisation: a restriction to members does not travel, as the members are users of the other installation (restrict it again on its settings page; only a member, an owner or an administrator can export a restricted project);
* refuses a file with an element this installation does not have (update it first), or with a design whose result disagrees with its own record (a damaged file);
* records the source organisation, exporter and date in the audit trail.

The file is not signed. The check catches damage and careless edits, not a deliberate forgery, so check a calculation that comes from outside as you would any other.

Approvals travel as a record: the approver's name and date. A revision lapses an approval as it always does.

## Logs, error references and metrics

**Where the log is.**

| Installation | Log |
|---|---|
| Desktop app | `logs/server.log` in the data folder, as text. Open it from the menu: **Open server log**. A log over 5 MB is moved to `server.log.1` at the next start, so at most two are kept. |
| Container | the container's output, as JSON lines: `docker compose -f deploy/docker-compose.yml logs app` |
| Single process | stderr, as text, or as JSON with `CLP_LOG_FORMAT=json` |

Each line has the time (UTC), the level, the source and the request id.

* `clp.access` writes one line per request: the method, the path and its route template, the status, the time taken, and the user's and organisation's ids.
* `clp.error` writes an unexpected error with its traceback.
* `clp.client` writes an error a user's screen reported.
* Bodies, query strings, tokens, passwords, client addresses, names and emails are never written.
* `CLP_LOG_LEVEL=DEBUG` adds the health checks, which are otherwise written only when they fail.

**A user reports "Something went wrong on the server. Quote reference 3f9c...".** The reference is the request's id. Search the log for it:

```bash
grep 3f9c2d1e7a4b4c0d9e8f7a6b5c4d3e2f "%APPDATA%/CivilLabPro OS/logs/server.log"           # desktop, from Git Bash
docker compose -f deploy/docker-compose.yml logs app | grep 3f9c2d1e7a4b4c0d9e8f7a6b5c4d3e2f   # container
```

The `clp.error` line has the traceback and the `clp.access` line has who and where. A reverse proxy that sets `X-Request-ID` makes its own log and this one share the id.

**A screen stopped working.** The user sees "This screen stopped working" with **Try again** and **Reload**. If they were signed in, a `clp.client` line holds the message, the stack, the screen and the client's version.

**Metrics.** Set `CLP_METRICS_TOKEN` (at least 32 random characters) and scrape `GET /api/v1/metrics` with that bearer token. The endpoint is not found while the token is unset. A Prometheus scrape job:

```yaml
- job_name: civillabpro
  metrics_path: /api/v1/metrics
  authorization: { credentials: <the token> }
  static_configs: [{ targets: ["civillabpro.example.in:8000"] }]
```

| Series | What it counts |
|---|---|
| `clp_http_requests_total{method,route,status}` | requests answered, by route template (`unmatched` for no route) |
| `clp_http_request_duration_seconds{method,route}` | a histogram of the time taken, 5 ms to 10 s |
| `clp_http_requests_in_progress` | requests being answered now |
| `clp_unhandled_errors_total` | unexpected errors (each is in the log under its reference) |
| `clp_client_errors_total` | errors reported from users' screens |
| `clp_build_info{version,database}`, `clp_process_start_time_seconds` | what is running and since when |

The counts belong to the process and start again at a restart. Run one server process per scrape target, as the container does.

## Mail: invitations and password resets

Without a mail server the application mails nothing:

* an administrator who invites someone, or sends a password link from **Users and roles**, is shown the link to copy and hand over;
* the sign-in page's **Forgot your password?** says to ask an owner or administrator for a link.

This is the desktop app's usual state.

With a mail server, invitations and links are mailed, and anyone can ask for a reset link for their own account. The settings, in `deploy/.env` or `backend/.env`:

| Setting | Meaning |
|---|---|
| `CLP_SMTP_HOST` | the mail server; empty: no mail |
| `CLP_SMTP_PORT` | 587 by default |
| `CLP_SMTP_SECURITY` | `starttls` (port 587, the default), `ssl` (port 465), or `none` for a relay on the local network |
| `CLP_SMTP_USERNAME`, `CLP_SMTP_PASSWORD` | the login, if the server wants one |
| `CLP_SMTP_FROM` | the sender, required with a host: `CivilLabPro OS <noreply@example.in>` |
| `CLP_PUBLIC_URL` | the address people open the application at, for the links in mail. Unset: the address each request came to, which is right behind a proxy that passes the host and scheme (the container runs uvicorn with `--proxy-headers`) |
| `CLP_INVITATION_DAYS`, `CLP_RESET_LINK_MINUTES` | how long a link works: 7 days and 60 minutes by default |

How the links behave:

* **Use.** Each link works once. A newer link of the same kind ends the older one. Setting a password ends every link and every session of that user.
* **When the mail fails** (the server refused the login, or could not be reached), the administrator is shown the link with the reason. The log holds a `clp.mail` warning with the server's error but no address.
* **An anonymous reset request** answers the same whether or not the email has an account, and the mail goes after the answer. One request in 2 minutes per account is mailed; the others are answered and dropped.

Who may send links:

* Owners and administrators (`user:manage`) invite people and send links.
* Only an owner may invite an owner, or send an owner a link.

To check the settings, invite yourself at another address. If the mail does not arrive, the dialog shows why and the log has the server's answer.
