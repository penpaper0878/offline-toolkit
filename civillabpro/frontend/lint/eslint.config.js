// ESLint for the web client: run from frontend/ with `npm run lint`.
// The React hooks rules are the point (UI-013); the JavaScript and typescript-eslint recommended sets catch the rest.
// Type checking stays with `tsc -b` (TypeScript 7); this parser only reads the syntax.
import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist/", "dev-dist/", "lint/", "node_modules/"] },
  {
    files: ["src/**/*.{ts,tsx}", "vite.config.ts"],
    extends: [js.configs.recommended, ...tseslint.configs.recommended, reactHooks.configs.flat["recommended-latest"]],
    languageOptions: { ecmaVersion: 2022, globals: { ...globals.browser, ...globals.node } },
    linterOptions: { reportUnusedDisableDirectives: "error" },
  },
);
