import type { StandardsSearchHit } from "../api/types";

/** Where in the library a search hit was found. */
export const FOUND_IN: Record<StandardsSearchHit["found_in"], string> = {
  standard: "Register", clause: "Clause entry", note: "Note", engines: "Cited by the engines",
};

/** A standard or a clause, as the Ctrl K palette lists it. */
export interface LibraryLine { key: string; standardId: string; clause: string; title: string; subtitle: string }

/** The library's hits as the palette lists them (STD-004): one line for each standard or clause, at most `max`, in the order the
 * library ranks them (a clause written out first). A clause found in its entry, in a note and among the engines' uses is listed
 * once, where it was found first. */
export function libraryLines(hits: StandardsSearchHit[], max = 6): LibraryLine[] {
  const lines: LibraryLine[] = [];
  const seen = new Set<string>();
  for (const h of hits) {
    const key = `${h.standard_id}|${h.clause}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const ref = h.clause ? `${h.standard}, ${h.clause}` : h.standard;
    lines.push({ key, standardId: h.standard_id, clause: h.clause, title: h.title ? `${ref}  ${h.title}` : ref, subtitle: FOUND_IN[h.found_in] });
    if (lines.length === max) break;
  }
  return lines;
}
