import AddOutlined from "@mui/icons-material/AddOutlined";
import DownloadOutlined from "@mui/icons-material/DownloadOutlined";
import EventRepeatOutlined from "@mui/icons-material/EventRepeatOutlined";
import LibraryAddOutlined from "@mui/icons-material/LibraryAddOutlined";
import SearchOutlined from "@mui/icons-material/SearchOutlined";
import UploadFileOutlined from "@mui/icons-material/UploadFileOutlined";
import WarningAmberOutlined from "@mui/icons-material/WarningAmberOutlined";
import Button from "@mui/material/Button";
import InputAdornment from "@mui/material/InputAdornment";
import TextField from "@mui/material/TextField";
import Tooltip from "@mui/material/Tooltip";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, type ApiError, download } from "../api/client";
import { useInvalidatingMutation, useStandardBookmarks, useStandards, useStandardsSearch } from "../api/hooks";
import type { BuiltInResult } from "../api/types";
import { Card, Empty, PageHeader } from "../components/Card";
import { clauseUrl, ImportStandardsDialog, KIND_LABEL, outOfForce, StandardDialog, StandardStatusChip } from "../components/Standards";
import { fmtDate } from "../lib/format";
import { FOUND_IN } from "../lib/librarySearch";
import { lastChecked, statusCheckReminder } from "../lib/statusCheck";
import { useDebounced, useOnChange, useTab } from "../shell/hooks";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";

const th = "py-2 px-2 font-semibold";
const td = "py-1.5 px-2";

function SearchResults({ q }: { q: string }) {
  const res = useStandardsSearch(q);
  if (q.trim().length < 2) return null;
  const hits = res.data?.hits ?? [];
  return (
    <Card title={res.isFetching ? "Searching" : `${res.data?.total ?? 0} found`}>
      {hits.length === 0 ? (
        <Empty title={res.isFetching ? "Searching" : "Nothing found"}>
          <span>The search reads the register, the clause entries, the notes and what the engines cite each clause for. Write a clause as Cl. 26.5.1.1 or Table 19.</span>
        </Empty>
      ) : (
        <ul className="m-0 p-0 list-none" aria-label="Search results">
          {hits.map((h) => (
            <li key={`${h.standard_id}-${h.clause}-${h.found_in}`} className="px-3 py-2 border-b border-[var(--clp-border)] last:border-0">
              <div className="flex items-baseline gap-2">
                <Link to={clauseUrl(h.standard_id, h.clause)} className="font-semibold text-[var(--clp-accent)] no-underline hover:underline">
                  {h.standard}{h.clause ? `, ${h.clause}` : ""}
                </Link>
                {h.title && <span className="text-[var(--clp-ink-2)] truncate">{h.title}</span>}
                <span className="ml-auto text-[11px] text-[var(--clp-ink-3)] whitespace-nowrap">{FOUND_IN[h.found_in]}</span>
              </div>
              {h.snippet && <div className="mt-0.5 text-[12px] text-[var(--clp-ink-2)]">{h.snippet}</div>}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

export function StandardsPage() {
  useTab("Standards library");
  const can = useAuth((s) => s.can);
  const notify = useUi((s) => s.notify);
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const [query, setQuery] = useState(params.get("q") ?? "");
  // The address can change under the page too: "Show all" in the Ctrl K palette opens it with another search (STD-004).
  useOnChange(params.get("q") ?? "", setQuery);
  const q = useDebounced(query, 250);
  const standards = useStandards();
  const bookmarks = useStandardBookmarks();
  const [adding, setAdding] = useState(false);
  const [importing, setImporting] = useState(false);
  const fail = (e: unknown) => notify((e as ApiError).message, "error");
  const loadBuiltIn = useInvalidatingMutation(() => api<BuiltInResult>("/standards/load-built-in", { method: "POST" }));
  const load = () => loadBuiltIn.mutate(undefined, {
    onSuccess: (r) => notify(r.added.length ? `${r.added.length} standards added: ${r.added.join(", ")}.` : "The register already holds every built-in standard.", "success"),
    onError: fail,
  });
  const list = standards.data ?? [];
  const warned = list.filter((s) => outOfForce(s.status) && s.cited_clauses > 0);
  const reminder = statusCheckReminder(list);

  return (
    <div className="p-5 max-w-[1400px] mx-auto flex flex-col gap-3">
      <PageHeader title="Standards library" subtitle="The organisation's register of standards, the clauses the engines cite, its notes on them and your bookmarks. No code text is shipped: add your own entries, or licensed text you hold.">
        {can("standards:manage") && <>
          <Tooltip describeChild title="Add the standards CivilLabPro's engines and estimates rest on; entries you have are kept as they are">
            <Button startIcon={<LibraryAddOutlined />} onClick={load} disabled={loadBuiltIn.isPending}>Load the built-in register</Button>
          </Tooltip>
          <Button startIcon={<UploadFileOutlined />} onClick={() => setImporting(true)}>Import</Button>
          <Button variant="contained" startIcon={<AddOutlined />} onClick={() => setAdding(true)}>Add a standard</Button>
        </>}
      </PageHeader>

      <TextField value={query} onChange={(e) => { setQuery(e.target.value); setParams(e.target.value ? { q: e.target.value } : {}, { replace: true }); }}
        placeholder="Search: a clause (Cl. 26.5.1.1, Table 19), a word (punching, cover), a standard (IS 875)" size="small"
        slotProps={{ htmlInput: { "aria-label": "Search the standards library" }, input: { startAdornment: <InputAdornment position="start"><SearchOutlined fontSize="small" /></InputAdornment> } }} />
      <SearchResults q={q} />

      {warned.map((s) => (
        <div key={s.id} role="alert" className="flex items-center gap-2 px-3 py-2 rounded border text-[12.5px] border-[color-mix(in_srgb,var(--clp-bad)_45%,transparent)] bg-[color-mix(in_srgb,var(--clp-bad)_8%,transparent)]">
          <WarningAmberOutlined fontSize="small" className="text-[var(--clp-bad)]" />
          <span>Your register marks <b>{s.key}</b> {s.status === "withdrawn" ? "withdrawn" : `superseded${s.superseded_by ? ` by ${s.superseded_by}` : ""}`}; the engines still cite {s.cited_clauses} of its clauses. Check the designs that rest on it.</span>
        </div>
      ))}
      {reminder && (
        <div role="status" className="flex items-center gap-2 px-3 py-2 rounded border text-[12.5px] border-[color-mix(in_srgb,var(--clp-warn)_45%,transparent)] bg-[color-mix(in_srgb,var(--clp-warn)_8%,transparent)]">
          <EventRepeatOutlined fontSize="small" className="text-[var(--clp-warn)]" />
          <span>{reminder}</span>
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_340px] gap-3 items-start">
        <Card title="Register" action={list.length > 0 && <div className="flex gap-1">
          <Tooltip describeChild title="The register, one row a standard"><Button size="small" startIcon={<DownloadOutlined />} onClick={() => download("/standards/export.csv", "register-of-standards.csv").catch(fail)}>CSV</Button></Tooltip>
          <Tooltip describeChild title="Every standard's amendments, one row each"><Button size="small" startIcon={<DownloadOutlined />} onClick={() => download("/standards/amendments/export.csv", "amendments-of-standards.csv").catch(fail)}>Amendments CSV</Button></Tooltip>
        </div>}>
          {list.length === 0 ? (
            <Empty title={standards.isLoading ? "Loading" : "The register is empty"}>
              <span>Load the built-in register for the standards CivilLabPro's engines cite (IS 456, SP 16, SP 24, IS 2502, IS 1786, IS 875 Parts 1 and 2, IS 2911, IS 1893 Parts 1 and 3, IS 3370 Parts 1, 2 and 4, the CPHEEO water supply manual, and the IS 1200 parts), or add your own.</span>
              {can("standards:manage") && <Button variant="contained" startIcon={<LibraryAddOutlined />} onClick={load} disabled={loadBuiltIn.isPending}>Load the built-in register</Button>}
            </Empty>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-[13px] border-collapse" aria-label="Register of standards">
                <thead><tr className="text-left text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                  <th className={th}>Standard</th><th className={th}>Title</th><th className={th}>Status</th>
                  <th className={`${th} text-right`}>Amendments</th><th className={`${th} text-right`}>Cited clauses</th><th className={`${th} text-right`}>Entries</th>
                  <th className={`${th} text-right`}>Notes</th><th className={th}>Checked</th></tr></thead>
                <tbody>
                  {list.map((s) => (
                    <tr key={s.id} className="border-b border-[var(--clp-border)] last:border-0 hover:bg-[var(--clp-panel-2)]">
                      <td className={`${td} whitespace-nowrap`}><Link to={`/standards/${s.id}`} className="font-semibold text-[var(--clp-accent)] no-underline hover:underline">{s.key}</Link></td>
                      <td className={`${td} min-w-[200px]`}>{s.title}<div className="text-[11.5px] text-[var(--clp-ink-3)]">{KIND_LABEL[s.kind]}{s.body ? `, ${s.body}` : ""}</div></td>
                      <td className={`${td} whitespace-nowrap`}><StandardStatusChip status={s.status} />{s.reaffirmed ? <span className="ml-1 text-[11px] text-[var(--clp-ink-3)]">reaff. {s.reaffirmed}</span> : null}</td>
                      <td className={`${td} text-right num`}>{s.amendments.length || ""}</td>
                      <td className={`${td} text-right num`}>{s.cited_clauses || ""}</td>
                      <td className={`${td} text-right num`}>{s.clause_entries || ""}</td>
                      <td className={`${td} text-right num`}>{s.note_count || ""}</td>
                      <td className={`${td} whitespace-nowrap ${s.check_due ? "text-[var(--clp-warn)]" : "text-[var(--clp-ink-2)]"}`}
                        title={s.check_due ? `Due for a check: ${lastChecked(s)}` : undefined}>{s.checked_on ? fmtDate(s.checked_on) : s.check_due ? "Not dated" : ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card title="My bookmarks">
          {(bookmarks.data ?? []).length === 0 ? (
            <Empty title="No bookmarks"><span>Bookmark a clause from its page to keep it at hand. Your bookmarks are your own.</span></Empty>
          ) : (
            <ul className="m-0 p-0 list-none" aria-label="My bookmarks">
              {bookmarks.data!.map((b) => (
                <li key={b.id} className="px-3 py-1.5 border-b border-[var(--clp-border)] last:border-0">
                  <Link to={clauseUrl(b.standard_id, b.clause)} className="font-semibold text-[var(--clp-accent)] no-underline hover:underline">
                    {b.standard}{b.clause ? `, ${b.clause}` : ""}
                  </Link>
                  <div className="text-[12px] text-[var(--clp-ink-2)] truncate">{b.clause ? b.clause_title : b.standard_title}{b.note ? ` (${b.note})` : ""}</div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <StandardDialog open={adding} onClose={() => setAdding(false)} standard={null} onSaved={(s) => navigate(`/standards/${s.id}`)} />
      <ImportStandardsDialog open={importing} onClose={() => setImporting(false)} title="Import into the register" path="/standards/import"
        help="A CSV file or an Excel workbook (first sheet) with a header row: the standard as cited (IS 456:2000), or designation and year in two columns; the title; and as you have them kind, status, reaffirmed, superseded by, publisher, committee, checked on (a date) and notes. A standard the register holds is updated; an empty cell keeps what is there. A file with an amendment column instead lists amendments, one a row: the standard, the amendment's number, and as you have them its date, what it changes and the clauses it touches (Cl. 5.1; Cl. 17.5). They are added to the standards the register holds, or update the ones listed. Both CSV exports read back." />
    </div>
  );
}
