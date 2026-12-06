import LibraryAddOutlined from "@mui/icons-material/LibraryAddOutlined";
import Button from "@mui/material/Button";
import { useEffect } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, type ApiError } from "../api/client";
import { useInvalidatingMutation, useResolveRef } from "../api/hooks";
import type { BuiltInResult } from "../api/types";
import { Card, Empty, PageHeader } from "../components/Card";
import { clauseUrl } from "../components/Standards";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";

/** A calculation's reference, opened in the library: one clause goes straight to its page; several are listed; one whose edition the
 * register lacks says so, with the built-in register to load where it holds the edition. */
export function CitePage() {
  const [params] = useSearchParams();
  const ref = params.get("ref") ?? "";
  const res = useResolveRef(ref);
  const navigate = useNavigate();
  const can = useAuth((s) => s.can);
  const notify = useUi((s) => s.notify);
  const load = useInvalidatingMutation(() => api<BuiltInResult>("/standards/load-built-in", { method: "POST" }));
  const cits = res.data?.citations ?? [];
  const only = cits.length === 1 && cits[0].standard_id ? cits[0] : null;

  useEffect(() => { if (only) navigate(clauseUrl(only.standard_id!, only.clause), { replace: true }); }, [only, navigate]);

  if (res.error) return <div className="p-8">{(res.error as ApiError).message}</div>;
  if (!res.data || only) return <div className="p-6 text-[var(--clp-ink-3)]">Opening {ref}</div>;
  const missing = cits.filter((c) => !c.standard_id);

  return (
    <div className="p-5 max-w-[900px] mx-auto flex flex-col gap-3">
      <PageHeader title={ref} subtitle="A reference from a calculation" />
      <Card title="The clauses it cites">
        {cits.length === 0 ? (
          <Empty title="This is not a reference to a standard"><span>Inputs, statics and the code register's interpretations are not in the library.</span></Empty>
        ) : (
          <ul className="m-0 p-0 list-none">
            {cits.map((c) => (
              <li key={`${c.standard}-${c.clause}`} className="px-3 py-2 border-b border-[var(--clp-border)] last:border-0">
                {c.standard_id ? (
                  <Link to={clauseUrl(c.standard_id, c.clause)} className="font-semibold text-[var(--clp-accent)] no-underline hover:underline">
                    {c.standard}{c.clause ? `, ${c.clause}` : ""}{c.detail ? ` ${c.detail}` : ""}
                  </Link>
                ) : <span className="font-semibold">{c.standard}{c.clause ? `, ${c.clause}` : ""}</span>}
                {c.title && <span className="ml-2 text-[var(--clp-ink-2)]">{c.title}</span>}
                {!c.standard_id && <span className="ml-2 text-[12px] text-[var(--clp-ink-3)]">not in your register</span>}
              </li>
            ))}
          </ul>
        )}
      </Card>
      {missing.length > 0 && (
        <Card>
          <Empty title={`${[...new Set(missing.map((c) => c.standard))].join(", ")} is not in your organisation's register`}>
            {missing.some((c) => c.built_in) && can("standards:manage") ? (
              <Button variant="contained" startIcon={<LibraryAddOutlined />} disabled={load.isPending}
                onClick={() => load.mutate(undefined, { onSuccess: () => void res.refetch(), onError: (e) => notify((e as ApiError).message, "error") })}>
                Load the built-in register
              </Button>
            ) : <span>{can("standards:manage") ? <Link to="/standards">Add it to the register</Link> : "Ask one who keeps the register to add it."}</span>}
          </Empty>
        </Card>
      )}
    </div>
  );
}
