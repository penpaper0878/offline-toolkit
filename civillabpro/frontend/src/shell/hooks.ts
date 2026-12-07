import { useColorScheme } from "@mui/material/styles";
import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { type RibbonGroup, useUi } from "../stores/ui";

/** Registers the current page as a workspace tab. */
export function useTab(title: string | undefined) {
  const { pathname } = useLocation();
  const openTab = useUi((s) => s.openTab);
  useEffect(() => {
    if (title) openTab({ path: pathname, title });
    if (title) document.title = `${title} - CivilLabPro OS`;
  }, [pathname, title, openTab]);
}

/** Shows a contextual ribbon tab while the calling page is mounted. Pass the values the actions depend on as deps. */
export function useRibbon(tab: string, build: () => RibbonGroup[], deps: unknown[]) {
  const setRibbon = useUi((s) => s.setRibbon);
  useEffect(() => {
    setRibbon(tab, build());
    return () => setRibbon(null, []);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the caller lists what build() reads, as deps
  }, [tab, setRibbon, ...deps]);
}

export function useThemeToggle() {
  const { mode, systemMode, setMode } = useColorScheme();
  const resolved = (mode === "system" ? systemMode : mode) ?? "light";
  return { dark: resolved === "dark", toggle: () => setMode(resolved === "dark" ? "light" : "dark") };
}

export function isTyping(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  return !!el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable);
}

export const SHORTCUTS: { keys: string; action: string }[] = [
  { keys: "Ctrl K", action: "Search everywhere and run commands" },
  { keys: "Alt 1 / 2 / 3 / 4 / 5", action: "Dashboard / Projects / Structural design / Quantity estimation / Standards library" },
  { keys: "Alt C", action: "Floating calculator" },
  { keys: "Alt T", action: "Light or dark theme" },
  { keys: "Alt B", action: "Collapse or expand the sidebar" },
  { keys: "Ctrl S", action: "Save the design or the estimate" },
  { keys: "Alt R", action: "Download the PDF report (design workspace)" },
  { keys: "Alt W", action: "Close the current tab" },
  { keys: "?", action: "Keyboard shortcuts" },
];

/** The value once it has stopped changing for ``ms`` milliseconds: for searching as one types. */
export function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}

/**
 * Calls ``reset`` while rendering, whenever ``key`` differs from the one of the last render: React's way to adjust state
 * to a changed prop without an effect, which would first show the stale state for a frame
 * (react.dev, "You might not need an effect": adjusting some state when a prop changes). The state starts right on the
 * first render, so ``reset`` is not called then.
 */
export function useOnChange<T>(key: T, reset: (key: T) => void) {
  const [seen, setSeen] = useState(key);
  if (!Object.is(seen, key)) {
    setSeen(key);
    reset(key);
  }
}
