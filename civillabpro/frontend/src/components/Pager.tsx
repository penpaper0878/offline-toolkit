import FirstPage from "@mui/icons-material/FirstPage";
import LastPage from "@mui/icons-material/LastPage";
import NavigateBefore from "@mui/icons-material/NavigateBefore";
import NavigateNext from "@mui/icons-material/NavigateNext";
import IconButton from "@mui/material/IconButton";
import { useState } from "react";

/** A long table's rows a page at a time (WAT-040): a network's thousands of pipes would otherwise put tens of thousands of cells in
 * the page. The page in view, kept within the pages there are as rows come and go, and a way to show the page that holds a row. */
export function usePaging(total: number, size: number) {
  const [wanted, setPage] = useState(0);
  const pages = Math.max(1, Math.ceil(total / size));
  const page = Math.min(wanted, pages - 1);
  return { page, pages, size, total, start: page * size, end: Math.min(total, (page + 1) * size), setPage, showRow: (row: number) => setPage(Math.floor(row / size)) };
}
export type Paging = ReturnType<typeof usePaging>;

/** The pager under a long table: the rows in view and of how many, the first, previous, next and last pages, and a page by its number.
 * A table that fits one page has none. */
export function Pager({ paging, label }: { paging: Paging; label: string }) {
  const { page, pages, start, end, total, setPage } = paging;
  const [draft, setDraft] = useState<string | null>(null);
  if (pages <= 1) return null;
  const go = (p: number) => { setDraft(null); setPage(Math.max(0, Math.min(pages - 1, p))); };
  const icon = { fontSize: 16 };
  return (
    <nav className="flex flex-wrap items-center gap-x-1 text-[11.5px] text-[var(--clp-ink-2)]" aria-label={`Pages of ${label}`}>
      <span className="num mr-1" aria-live="polite">Rows {(start + 1).toLocaleString("en-IN")} to {end.toLocaleString("en-IN")} of {total.toLocaleString("en-IN")}</span>
      <IconButton size="small" aria-label="First page" disabled={page === 0} onClick={() => go(0)}><FirstPage sx={icon} /></IconButton>
      <IconButton size="small" aria-label="Previous page" disabled={page === 0} onClick={() => go(page - 1)}><NavigateBefore sx={icon} /></IconButton>
      <label className="flex items-center gap-1">
        Page
        <input aria-label={`Page of ${label}`} inputMode="numeric" value={draft ?? String(page + 1)} onChange={(e) => setDraft(e.target.value)}
          onBlur={() => setDraft(null)}
          onKeyDown={(e) => {
            if (e.key !== "Enter") return;
            const n = Number(draft);
            if (Number.isInteger(n) && n >= 1) go(n - 1); else setDraft(null);
          }}
          className="w-12 h-6 px-1 text-right num bg-transparent border border-[var(--clp-border)] rounded text-[11.5px] text-[var(--clp-ink)]" />
        <span className="num">of {pages.toLocaleString("en-IN")}</span>
      </label>
      <IconButton size="small" aria-label="Next page" disabled={page >= pages - 1} onClick={() => go(page + 1)}><NavigateNext sx={icon} /></IconButton>
      <IconButton size="small" aria-label="Last page" disabled={page >= pages - 1} onClick={() => go(pages - 1)}><LastPage sx={icon} /></IconButton>
    </nav>
  );
}
