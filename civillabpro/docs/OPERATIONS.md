# Operations: data, project files, backup, restore, moving projects, logs, metrics, mail, sign-in limits and two-factor sign-in

What to keep, how to keep it, and how to bring it back, for each way CivilLabPro OS runs; and how to see what the server is doing.

## What holds your data

| Installation | Data | Where |
|---|---|---|
| Desktop app | one SQLite file, with its write-ahead log; the project files | `civillabpro.db` (and `-wal`, `-shm`) and the folder `civillabpro-files` in the data folder: Windows `%APPDATA%\CivilLabPro OS`, Linux `~/.config/CivilLabPro OS` |
| Small server, single process | one SQLite file; the project files | the path in `CLP_DATABASE_URL`; `CLP_STORAGE_DIR`, else `<database name>-files` beside the database file |
| Server | PostgreSQL 16; the project files | the database in `CLP_DATABASE_URL`; the folder `CLP_STORAGE_DIR` (the `files` volume in `deploy/docker-compose.yml`) or the bucket of `CLP_STORAGE=s3` |

**Project files** (drawings, soil reports, letters, photographs, PLAT-012) are kept apart from the database: the database holds each file's name, size, SHA-256 digest and the key of its contents, and the store holds the contents under `<organisation id>/<file id>`. A file whose contents are missing from the store, or no longer match the digest, is listed but not served ("restore it from a backup"); nothing else is affected.

### Project files in an object store

Set `CLP_STORAGE=s3` with `CLP_S3_ENDPOINT` (`https://s3.ap-south-1.amazonaws.com`, `http://minio:9000`, an R2 account URL), `CLP_S3_BUCKET`, `CLP_S3_REGION`, `CLP_S3_ACCESS_KEY` and `CLP_S3_SECRET_KEY`, and optionally `CLP_S3_PREFIX`. Requests are path-style and signed with AWS Signature Version 4. The key needs `s3:PutObject`, `s3:GetObject` and `s3:DeleteObject` on the bucket (or the prefix) and nothing else. Keep the bucket private: files are served through the application, which checks who may open the project. Moving from the folder to a bucket is a copy of the folder's contents to the bucket (under the prefix), keys unchanged (`aws s3 sync /data/files s3://<bucket>/<prefix>/`), then the setting.

`CLP_FILE_MAX_MB` (25) is the largest file one upload may carry. A reverse proxy in front must let a request that large through (nginx: `client_max_body_size 26m;`).

The signing key (`CLP_JWT_SECRET`; on the desktop, `secret.key` in the data folder) only signs sessions. Losing it signs everyone out and loses no data.

## Back up

**Desktop app or a single-organisation SQLite server.**

1. The organisation's owner opens **Data and backup** (sidebar; on the desktop also File, Back up data) and chooses **Download a backup**.
2. The server writes a consistent copy with SQLite's `VACUUM INTO` while it keeps running, puts the contents of every project file the copy lists into it (a table `clp_backup_files`), and the browser saves it as `civillabpro-backup-<date>.db`. The backup is still one file; it is larger by the size of the files.
3. Keep copies somewhere other than the computer they came from, and guard them as the data itself: a backup holds every project, and the keys of everyone's two-factor sign-in (IDN-015, D82).

A file whose contents are already missing or damaged in the store is left out of the backup, and the audit trail says how many ("Database backed up with 12 files, 1 of them missing or damaged in the file storage and left out").

The button refuses a database that holds more than one organisation, so that no owner can download another tenant's data. Such a server is backed up as a whole at the server.

**SQLite server, by hand.** Stop the service and copy the file with its `-wal` and `-shm` files, and the files folder. Or, with it running, run `sqlite3 <file> "VACUUM INTO '<backup>.db'"` and copy the files folder after it (a file added in between is an extra object in the copy, which does no harm).

**PostgreSQL server.**

```bash
pg_dump --format=custom --file=civillabpro-$(date +%F).dump "$DATABASE_URL"
```

Schedule it (cron, or the platform's own backups) and keep the dumps off the server. Back up the project files with it, after the dump: the files folder (`docker run --rm -v civillabpro_files:/data/files -v "$PWD":/out alpine tar czf /out/files-$(date +%F).tgz -C /data files`), or the bucket (its versioning, or `aws s3 sync s3://<bucket> <copy>`). Taken after the dump, the copy of the files holds every file the dump lists.

## Restore

**Desktop app.**

1. Choose File, **Restore from backup**, and pick a `.db` backup.
2. The app stops its server, keeps the current data in the data folder as `civillabpro.before-restore-<date>.db`, puts the backup in its place and starts again.
3. A backup from an older version is brought up to date by the migrations on start. The project files the backup carries are written back to the files folder, and their table dropped from the database, before the server serves. If the backup cannot be opened, the previous data is put back and the app says so.
4. Sign in again afterwards.

To undo a restore, restore the kept `before-restore` file the same way.

**SQLite server.** Stop the service, replace the file (and remove its `-wal` and `-shm`), then start it. `python -m app.serve` migrates and writes the backup's project files back to the store before serving.

Files added after the backup stay in the store with nothing referring to them; they take space but nobody can reach them.

**PostgreSQL server.**

```bash
pg_restore --clean --if-exists --no-owner --dbname="$DATABASE_URL" civillabpro-2026-11-20.dump
alembic upgrade head        # if the dump is from an older version
```

Then put back the project files taken with that dump (the folder, or the bucket's objects); keys are unchanged, so nothing else is needed.

## Move a project between installations

From desktop to the office server, between colleagues, or from one organisation to another:

1. On the project's page choose **Export project**. That saves one `.clp.json` file with the project, every design, each design's revision history and its review record, the project's estimates with their measurement books and bills, the project's files (their contents in base64, so the archive is about a third larger than the files) and its document register with its transmittals. `GET /api/v1/projects/{id}/export?files=false` leaves out the files and, since its revisions are files, the register.
2. On the other installation choose **Import project** (on the Projects page, or on Data and backup) and pick the file.

The import:

* creates a new project in your organisation;
* brings the designs in as they were calculated, with the engine version that made them, and does not recalculate them (a revision recalculates as usual);
* brings the estimates in as drafts or issued as they were, each with its measurement book (entries recorded or checked as they were) and its bills (drafts and passed bills as they were, each entry still marked with the bill that paid it), their quantities still linked to the same designs (now the imported ones); schedules of rates and rate analyses are the organisation's, not the project's, and do not travel (an estimate keeps its rates);
* brings the project's files in under their names, descriptions and who added them, each checked against its size and SHA-256 digest (an archive whose file does not match is refused as damaged), and refuses a file larger than this installation's `CLP_FILE_MAX_MB`;
* brings the document register in as it was: each document with its revisions, each revision on its imported file (or the design's calculation it kept), and the transmittals, drafts and issued, with what each sent and its receipt; importing a register needs `document:write`, and an archive whose revisions or transmittals point to a file or revision it does not carry is refused as damaged;
* reads files of format version 1 (before estimates), 2, 3 (from 0.9.0: a superseded revision names who approved it), 4 (from 0.11.0: the project's files) and 5 (the document register);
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
| `clp_auth_rate_limited_total{limit}` | sign-in requests refused by a limit per address: `sign-in`, `reset` or `register` (see "Sign-in limits") |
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

## Two-factor sign-in

Each person may turn on two-factor sign-in on **Your account** (IDN-015, docs/modules/40-two-factor.md): signing in then asks for a code from an authenticator app as well as the password. There is nothing to set up on the server, but:

* **Keep the server's clock right.** The codes are worked out from the time; the server takes a code for its own 30 seconds and one either side. A server clock more than about a minute out refuses every code. Run NTP (`timedatectl set-ntp true` on most Linux servers; a container takes the host's clock). Phones set their clocks automatically.
* **A person who has lost the phone** signs in with one of their ten recovery codes. One who has lost the phone and the codes asks an owner or administrator (or anyone whose role manages users and may do all that they may, IDN-011), who resets it on **Users and roles** (the phone-with-a-cross button). Their sessions end; they sign in with the password alone and can set it up again. An owner's is reset only by another owner. With a single owner who has lost both, there is no one to reset it: keep a second owner, or keep the recovery codes with the organisation's papers.
* **Wrong codes count as failed sign-ins**, against the account (`CLP_MAX_FAILED_LOGINS`, `CLP_LOCKOUT_MINUTES`) and against the address (below).
* **The keys are in the database** (D82), not encrypted: guard database backups and dumps as the data itself.
* **Everyone, by the organisation's rule** (IDN-018): the owner, once they have two factors on, turns on **Everyone signs in with two factors** on **Organisation**. Those without them are signed out at once and set them up as they next sign in, before going in; an invitation or a reset link asks for it too. Tell people before turning it on: each needs an authenticator app on a phone. Under the rule, a person moving to a new phone turns two factors off on **Your account** and is signed out, to set them up again; with a lost phone and lost codes, an administrator's reset does the same. A wrong code while setting up counts against the address, not the account.

## Single sign-on

An owner may have the organisation's people sign in through its OpenID Connect provider (IDN-013, docs/modules/48-single-sign-on.md), on **Organisation**. On the server:

* **The server must reach the provider.** It reads the provider's discovery document and keys, and exchanges each sign-in's code at its token endpoint, over HTTPS, server to server, with no redirect followed; ten seconds each. A firewall or proxy must let it out to those addresses. A provider at a plain `http` address is taken only on the server's own machine and never in production.
* **Set `CLP_PUBLIC_URL`** behind a proxy, so the redirect URI the card shows (and sends) is the address people use, `https://clp.example.in/api/v1/auth/sso/callback`. Register exactly that address at the provider.
* **Owners make the server fetch the addresses they type** (the issuer, and the endpoints its document names). On a shared server where anyone can register an organisation, keep the server where it cannot reach internal services it should not, or turn self-registration off.
* **The client secret is in the database**, not encrypted (as the two-factor keys, D82): guard backups and dumps. Rotate it at the provider and type the new one into the card.
* **Someone leaving**: deactivating them at the provider stops their next sign-in through it, not a session already open here (up to `CLP_REFRESH_TOKEN_DAYS`) or a password they may have. Deactivate them on **Users and roles** too.
* **Not on the desktop app**: its server is for one person on one machine, and its window opens other sites in the system browser.

## Sign-in limits

Each account is locked for 15 minutes after five failed sign-ins (`CLP_MAX_FAILED_LOGINS`, `CLP_LOCKOUT_MINUTES`). On top of that, the server limits what one address may do at the sign-in endpoints in a window of 15 minutes:

| Limit | What counts | Default | Setting |
|---|---|---|---|
| Failed sign-ins | a refused sign-in or two-factor code, a refused step of setting two factors up at sign-in, or a refused check or use of an invitation or reset link | 20 | `CLP_AUTH_FAILURES_PER_ADDRESS` |
| Reset requests | every **Forgot your password?** request | 5 | `CLP_AUTH_RESETS_PER_ADDRESS` |
| Registrations | every new organisation | 10 | `CLP_AUTH_REGISTRATIONS_PER_ADDRESS` |

`CLP_AUTH_RATE_WINDOW_MINUTES` sets the window, and `CLP_AUTH_RATE_LIMITS=false` turns the limits off. The desktop app turns them off, because its server answers only its own computer.

How the limits behave:

* **A refused request** gets the answer 429, "Too many failed sign-ins from this address. Try again in 12 minutes.", with a `Retry-After` header. Once an address reaches the failure limit, its sign-ins are refused until the window ends, the right password included.
* **Successful sign-ins and token refreshes are not counted.** An office behind one address works normally. An office whose people mistype their passwords 20 times in a quarter of an hour waits out the window; for a large office behind one address, raise `CLP_AUTH_FAILURES_PER_ADDRESS`.
* **The counts are kept in the server process's memory.** They start again at a restart, and each process keeps its own, so with several workers an address gets that many times the limits. The container runs one process.
* **To watch them**, use the metric `clp_auth_rate_limited_total{limit}` (`sign-in`, `reset` or `register`) and the `clp.security` warning. The warning, like every log line, is written without the address.

**Behind a proxy, give the server the real address.** The limits count the address uvicorn reports, and behind a proxy uvicorn takes it from `X-Forwarded-For`, but only from a peer it trusts (`FORWARDED_ALLOW_IPS`). In the compose file that setting is `CLP_FORWARDED_ALLOW_IPS`, with the default `*`. With `*`, uvicorn believes the first address in the header, which the client writes itself unless the proxy replaces it. Do one of these:

* **Have the proxy replace the header** with the address it sees, and let nothing but the proxy reach the container's port. When the proxy runs on the same host, publish the port on the loopback address only: `CLP_PORT=127.0.0.1:8000` in `deploy/.env`.
* **Or set `CLP_FORWARDED_ALLOW_IPS`** to the proxy's address or network, for example `172.18.0.1` or `10.0.0.0/8`. uvicorn then takes the last address in the header that the trusted proxy did not add.

Otherwise a client can claim a new address with every request and slip past the limits, though each account's lockout still holds. A client can also claim someone else's address and use up that address's count.

An nginx block that does the first, with a limit of its own on the sign-in endpoints (a second layer that counts every request, which matters when several servers share the load):

```nginx
limit_req_zone $binary_remote_addr zone=clp_auth:10m rate=30r/m;   # in the http block

location /api/v1/auth/ {
    limit_req zone=clp_auth burst=20 nodelay;
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For $remote_addr;   # replace the header, never append to it
}
location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For $remote_addr;
}
```

Keep the proxy's limit loose. The application already counts failures, and the client refreshes its session through `/api/v1/auth/` from each open tab.
