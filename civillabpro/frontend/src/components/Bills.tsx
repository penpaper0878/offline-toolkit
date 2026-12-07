import AddOutlined from "@mui/icons-material/AddOutlined";
import DeleteOutlined from "@mui/icons-material/DeleteOutlined";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import IconButton from "@mui/material/IconButton";
import MenuItem from "@mui/material/MenuItem";
import TextField from "@mui/material/TextField";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type ApiError } from "../api/client";
import { useInvalidatingMutation } from "../api/hooks";
import type { Bill, BillInput } from "../api/types";
import { useUi } from "../stores/ui";
import { input, Num } from "./EstimateCommon";

export const billTitle = (b: { kind: string; number: number }) => `${b.kind === "final" ? "Final bill" : "Running account bill"} No. ${b.number}`;

export function BillStatus({ bill }: { bill: { status: string } }) {
  const passed = bill.status === "passed";
  return <span className={`text-[12px] font-semibold ${passed ? "text-[var(--clp-ok)]" : "text-[var(--clp-ink-3)]"}`}>{passed ? "Passed" : "Draft"}</span>;
}

export const today = () => new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD in the user's own time zone

/** A new bill starts from the last one's premium and deductions, dated today. */
export function nextBill(last: Bill | undefined): BillInput {
  return { kind: "running", upto: today(), premium_pct: last?.premium_pct ?? 0, deductions: last?.deductions ?? [], notes: "" };
}

interface BillFormProps { onClose: () => void; estimateId: string; bill: Bill | null; initial: BillInput }

/** Prepare a bill, or change a draft: its date, kind, tender premium and deductions. The figures are worked out by the server. */
export function BillDialog({ open, ...props }: BillFormProps & { open: boolean }) {
  return <Dialog open={open} onClose={props.onClose} maxWidth="sm" fullWidth aria-label="Bill"><BillForm {...props} /></Dialog>;
}

/** The dialog's contents mount each time it opens, so the form starts from `initial` then. */
function BillForm({ onClose, estimateId, bill, initial }: BillFormProps) {
  const notify = useUi((s) => s.notify);
  const navigate = useNavigate();
  const [form, setForm] = useState<BillInput>(initial);
  const save = useInvalidatingMutation(() => bill
    ? api<Bill>(`/bills/${bill.id}`, { method: "PUT", body: form })
    : api<Bill>(`/estimates/${estimateId}/bills`, { method: "POST", body: form }));
  const setDed = (i: number, patch: Partial<{ label: string; pct: number }>) =>
    setForm({ ...form, deductions: form.deductions.map((d, k) => (k === i ? { ...d, ...patch } : d)) });
  const ok = !!form.upto && form.deductions.every((d) => d.label.trim()) && !save.isPending;
  return (
    <>
      <DialogTitle>{bill ? `Bill ${bill.number}: change the draft` : "Prepare a bill"}</DialogTitle>
      <DialogContent>
        <div className="flex flex-col gap-3 pt-1">
          <div className="grid grid-cols-1 sm:grid-cols-[1fr_170px] gap-2">
            <TextField select label="Kind of bill" value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value as BillInput["kind"] })}>
              <MenuItem value="running">Running account bill</MenuItem>
              <MenuItem value="final">Final bill (closes the measurement book)</MenuItem>
            </TextField>
            <TextField label="Work up to" type="date" value={form.upto} onChange={(e) => setForm({ ...form, upto: e.target.value })}
              slotProps={{ inputLabel: { shrink: true } }} />
          </div>
          <TextField label="Tender premium, percent" type="number" value={form.premium_pct}
            onChange={(e) => setForm({ ...form, premium_pct: e.target.value === "" ? 0 : Number(e.target.value) })}
            helperText="Above the estimate positive, below it negative; on the value of the work up to date." slotProps={{ htmlInput: { step: 0.01 } }} />
          <div>
            <div className="text-[12px] font-semibold text-[var(--clp-ink-2)] mb-1">Deductions, each a percentage of this bill</div>
            {form.deductions.length === 0 && <div className="text-[12px] text-[var(--clp-ink-3)] mb-1">None.</div>}
            {form.deductions.map((d, k) => (
              <div key={k} className="flex items-center gap-2 mb-1">
                <input className={input} aria-label={`Deduction ${k + 1}`} value={d.label} placeholder="e.g. Security deposit, Income tax, Labour cess"
                  onChange={(e) => setDed(k, { label: e.target.value })} />
                <Num value={d.pct} label={`Percentage, deduction ${k + 1}`} onChange={(v) => setDed(k, { pct: v ?? 0 })} width="w-[90px]" />
                <span className="text-[12px] text-[var(--clp-ink-3)]">%</span>
                <IconButton size="small" aria-label={`Remove deduction ${k + 1}`} onClick={() => setForm({ ...form, deductions: form.deductions.filter((_, x) => x !== k) })}>
                  <DeleteOutlined fontSize="small" /></IconButton>
              </div>
            ))}
            <Button size="small" startIcon={<AddOutlined />} disabled={form.deductions.length >= 20}
              onClick={() => setForm({ ...form, deductions: [...form.deductions, { label: "", pct: 0 }] })}>Add a deduction</Button>
          </div>
          <TextField label="Notes" value={form.notes} multiline minRows={2} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          <div className="text-[11.5px] text-[var(--clp-ink-3)]">
            The bill pays the entries of the measurement book checked up to its date and not paid before, at the issued estimate's rates.
            What earlier bills paid is taken as they were passed.
          </div>
        </div>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={!ok} onClick={() => save.mutate(undefined, {
          onSuccess: (b) => { notify(`Bill ${b.number} ${bill ? "changed" : "prepared"}`, "success"); onClose(); if (!bill) navigate(`/bills/${b.id}`); },
          onError: (e) => notify((e as ApiError).message, "error"),
        })}>{bill ? "Save" : "Prepare"}</Button>
      </DialogActions>
    </>
  );
}
