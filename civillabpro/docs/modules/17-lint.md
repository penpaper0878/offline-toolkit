# Module note: ESLint with the React hooks rules (UI-013)

Built 7 December 2026; released in 0.9.0 on 9 December 2026. The web client had TypeScript strict but no linter. The React hooks rules now run on every push, with no warnings allowed:

* the rules of hooks;
* exhaustive effect dependencies;
* the React compiler's checks.

| Item | State |
|---|---|
| UI-013 ESLint with the React hooks rules in CI | done |

## What runs

`npm run lint` in `frontend/` lints `src/` and `vite.config.ts` with three rule sets, and fails on any warning (`--max-warnings 0`):

| Rule set | Catches |
|---|---|
| `eslint-plugin-react-hooks`, `recommended-latest` | hooks called conditionally or outside a component, missing effect dependencies, and the React compiler's checks: state set from an effect, impure renders, refs read while rendering, mutated props, libraries the compiler cannot memoise |
| `@eslint/js` recommended | the usual JavaScript mistakes |
| `typescript-eslint` recommended (syntax only) | TypeScript-specific mistakes. Type checking stays with `tsc -b`. |

A disable comment that no longer suppresses anything is an error, so none outlive their reason. One remains, in `useRibbon`, whose dependencies are the caller's list by design.

CI runs the lint in the frontend job, between the type-check and the tests (`.github/workflows/civillabpro-ci.yml`).

## Why the linter is a package of its own

`frontend/lint/` has its own `package.json` and lock file, with ESLint, the plugins and **TypeScript 6**.

* The client compiles with TypeScript 7, the native compiler. Its npm package no longer carries the JavaScript compiler API.
* typescript-eslint's parser needs that API, and supports TypeScript up to 6.0.
* One `node_modules` cannot hold both versions under the name `typescript`. An npm override fails on the parser's peer dependency.

In the separate package the parser finds TypeScript 6, and the client keeps 7 for type-checking and the build. Install it once with `npm run lint:install` (CI does the same).

When a typescript-eslint release supports TypeScript 7, move these dependencies into the client's own `devDependencies` and delete the folder. Its canary builds already accept TypeScript 7.1.

## What the rules changed

The first run found 28 problems. None was a crash; all were fixed rather than switched off.

* **Hooks in dock panels (7).** The workspace's panels were lowercase arrow functions in an object, which the rule cannot tell from plain functions. They are now named components (`PropertiesPanel`, `ChecksPanel` and the rest). `PANELS` maps the saved layouts' panel ids to them, so saved layouts still open.

* **State set from an effect (19).** Each followed a prop by setting state in an effect. That renders the stale state first, then again. Three patterns replace them:
  * **Dialog contents mount with the dialog.** MUI unmounts a closed dialog's contents, so a form whose state lives inside the dialog starts from its props every time it opens. There is no reset effect. The dialogs split this way:
    * a bill;
    * a new estimate;
    * a rate analysis;
    * repricing;
    * a measurement book entry;
    * a standard;
    * a clause entry;
    * the Ctrl K palette.

    A refetch while a dialog is open no longer overwrites what is being typed.
  * **A default is derived, not stored.** These are worked out on each render, and state holds only what the user changed:
    * the schedule of rates offered, whether the first or the latest;
    * the pair of estimate revisions compared;
    * the palette's highlighted row, kept on the list as it shortens;
    * a number cell's text, which is the typed text while it has focus and the value otherwise.

    The bookmark note is a component keyed by its clause.
  * **`useOnChange(key, reset)`** (`shell/hooks.ts`) resets state while rendering when a key changes. This is React's documented "adjusting some state when a prop changes". It is used for:
    * the design's inputs, when another design, revision or element type opens;
    * the views picked in the drawing panels;
    * the drawing's fit, when another view or geometry is shown;
    * the estimate's draft, when the server's copy changes;
    * the ribbon's front tab, when a page brings its own.

* **The settings form's `watch()` (1).** It returns a new function each render, which the compiler cannot memoise. It is now `useWatch`.

* **An estimate history effect (1)** depended on a list rebuilt every render. That effect went with the derived default above.

## Tests

* Client (`src/shell/state.test.tsx`, 4):
  * `useOnChange`: no reset on the first render or for the same key; a reset for a new key, including a return to an earlier one.
  * The number cell: a half-typed number stays while focused, and the value shows otherwise.
  * A bill dialog drops what was typed when closed without saving.
  * The Ctrl K palette opens on an empty box with the first row highlighted.
* The lint was shown to fail on a probe file with a conditional hook, a state set from an effect and a missing dependency.
* The browser walkthrough runs every refactored screen: designs and their panels, the ribbon, rate analysis, estimates and their history, the measurement book, bills, the standards entry and the bookmark (ERRORS 0).
