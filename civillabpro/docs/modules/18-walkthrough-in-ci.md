# Module note: the browser walkthrough in CI (UI-014)

Built 7 December 2026; released in 0.9.0 on 9 December 2026. Until now, `e2e/walkthrough.js` ran only by hand in a session with both servers up. CI now runs it on every push that touches `civillabpro/`, so a change that breaks a screen fails the build.

| Item | State |
|---|---|
| UI-014 walkthrough script in CI (Playwright) | done |

## What the job does

The job is `walkthrough` in `.github/workflows/civillabpro-ci.yml`. It runs beside the backend and frontend jobs.

1. It installs the API (`pip install -e .`) and builds the web client (`npm run build`).
2. It installs Playwright from `e2e/package.json` and lock file, pinned to 1.63.0 (the version the walkthrough is developed with), and its Chromium with the system libraries.
3. It migrates a fresh SQLite database. The backup step needs an organisation alone in its database.
4. It starts the API with `CLP_STATIC_DIR` pointing at the built client. This is the single-process mode the image and the desktop app use, so the walkthrough exercises:
   * the production bundle;
   * its service worker;
   * the API's client routes, for example reloading `/admin/users`.
5. It runs the walkthrough against `http://127.0.0.1:8000`.

The walkthrough fails the job on a failed step or on any browser console error, from either the owner's or the reviewer's page.

What it covers:
* signing up, a project and its settings;
* every element designed, revised, compared, exported and printed;
* a schedule of rates, a rate analysis and an estimate issued by a reviewer;
* the measurement book checked and a bill passed;
* the estimate revised and compared;
* the standards library from a calculation;
* a project exported and imported;
* a backup;
* the theme, search, the calculator and a reload.

It takes about a minute and a half on top of the installs.

## When it fails

* On a failure the script prints the error and the console errors it had seen. It also saves every open page as `FAILED-<n>.png`: the owner's page and, during the review steps, the reviewer's.
* The job always uploads the run's folder as the artifact `civillabpro-walkthrough`, kept for 7 days. It holds:
  * the step screenshots;
  * every downloaded report, schedule, drawing, archive and backup;
  * `walkthrough.log`;
  * the API's `api.log`.

## Running it locally

Unchanged. Start the API on a fresh database and the web client, then run `node e2e/walkthrough.js <folder> [base URL]`.

* The base URL defaults to Vite's `http://127.0.0.1:5173`. Pass `http://127.0.0.1:8000` to run against the API serving a built client, as CI does.
* `npm ci` in `e2e/` installs the pinned Playwright. A machine with Playwright and a browser already installed can run the script as it is.

## Tests

The job's own check is the walkthrough itself. It was run here both ways, with ERRORS 0 each time:
* against Vite and the API;
* against the built client served by the API on port 8001, exactly as the job runs it (84 s).

The failure path was checked against a port with nothing listening: the script exited 1 and saved `FAILED-1.png`.
