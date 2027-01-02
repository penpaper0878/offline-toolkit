# CivilLabPro OS desktop

The whole platform on one computer, without a network: an Electron window over the one-process server (API and web
client), with the data in a SQLite file in the user's own folder.

## How it works

1. The shell (`main.js`) shows a starting page and picks a port on `127.0.0.1`. It keeps the port from the last start
   while it is free, so that the sign-in and the saved panel layouts carry over.
2. It starts the server (`launcher.js`): the bundled `clp-server` in an installed copy, or the backend's virtual
   environment in a checkout. The server runs with `CLP_ENV=production`, SQLite in the data folder, the bundled web
   client, and a signing key made once for this install.
3. The server brings the database to the latest schema (`app/serve.py`, Alembic), then serves. The shell waits for
   `/api/v1/health` and loads the client.
4. On quit, the shell stops the server. The server also watches the shell (`--parent-pid`) and shuts itself down if
   the shell ever dies without stopping it.

The window stays on the local server; links elsewhere open in the system browser. Nothing listens beyond this computer.

| What | Where |
|---|---|
| Database | `civillabpro.db` in the data folder |
| Project files | `civillabpro-files` in the data folder, one file a stored file, named by its id (the names are in the database) |
| Server log | `logs/server.log` in the data folder (File, Open server log), as text with a request id on each line; over 5 MB it becomes `server.log.1` at the next start |
| Data folder | Windows `%APPDATA%\CivilLabPro OS`; Linux `~/.config/CivilLabPro OS`; or `CLP_DESKTOP_DATA` (a portable copy, a test) |

On the first start, create an organisation as on the web. Approving a design still needs a second person (the
four-eyes rule): add a reviewer under Users and roles. To back up, use File, Back up data (or Data and backup in the
sidebar); to restore, File, Restore from backup. The backup is one `.db` file with the project files inside it; a restore
writes them back to the files folder when the server starts. See `docs/OPERATIONS.md`.

## Run from a checkout

```bash
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"   # once
cd ../frontend && npm ci && npm run build
cd ../desktop && npm ci && npm start
```

`npm run smoke` starts the app and checks it whole, without showing the window. It signs up, designs every element (the
continuous beam by both methods), and fetches each design's PDF and Word reports, Excel and DXF through the window. It
then adds a file to the project, backs up the database, adds a project and deletes the file, restores the backup, and
checks that the project is gone, the designs are back and the file comes back whole. It exits 0 when all is well.

## Build an installer

Build on the platform the installer is for: PyInstaller does not cross-compile.

```bash
cd frontend && npm ci && npm run build                   # the web client
cd .. && python -m pip install -e "./backend[desktop]"
python desktop/scripts/build_server.py                    # desktop/build/clp-server
cd desktop && npm ci
npm run dist:linux                                        # dist/CivilLabPro-OS-<version>-linux-x86_64.AppImage
npm run dist:win                                          # dist/CivilLabPro-OS-<version>-win-x64.exe (NSIS), on Windows
```

`.github/workflows/civillabpro-desktop.yml` does all of this on Ubuntu and Windows. It runs the smoke test on each
packaged app, then on what a user runs: the Windows installer installed silently for the user (it goes to
`%LOCALAPPDATA%\Programs\CivilLabPro OS`) and the installed app; the AppImage itself, with
`--appimage-extract-and-run` as on a system without FUSE 2. Only installers that pass are kept, as build artifacts
for 14 days, and released.

## Release

Set the version in `package.json` (and `package-lock.json`), `backend/pyproject.toml` and `backend/app/__init__.py`,
commit, then make a tag `civillabpro-v<version>` on the release's last commit, in either of two ways. Name that commit
where work has been committed after it (0.13.0's is `12ada89`): a tag on the branch's tip would build that work into
the release.

* with git:

  ```bash
  git tag civillabpro-v0.13.0 12ada89 && git push origin civillabpro-v0.13.0
  ```

* or on GitHub: the repository's **Releases**, **Draft a new release**; under **Choose a tag** type
  `civillabpro-v0.13.0` and pick **Create new tag on publish**; the **Target** is the release's last commit (under
  **Recent commits**), or the branch while nothing follows it; then **Publish release**. Title and notes may be left
  empty.

The tag starts the workflow: it builds and smoke-tests both installers, checks the tag against `package.json`, and
publishes them with `SHA256SUMS.txt`, about 20 minutes later. A tag pushed with git gets a new release, named for the
version, with `release-notes.md` as its text (`{version}` filled in); a release made on GitHub gets the three files
attached, and that title and text where it has none. A release stays until it is deleted; the build artifacts expire.

## Limits

* The installers are not code-signed (not required), so Windows SmartScreen warns on the first run: choose
  More info, then Run anyway.
* No automatic updates: install the new version over the old one; the data folder is kept and migrated on start
  (PLAT-011).
* No macOS build yet.
* One computer, one database: no sync with a server (designed in ARCHITECTURE.md, phase 2).
