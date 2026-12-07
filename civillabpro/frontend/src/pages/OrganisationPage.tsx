import DeleteOutlined from "@mui/icons-material/DeleteOutlined";
import UploadOutlined from "@mui/icons-material/UploadOutlined";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import MenuItem from "@mui/material/MenuItem";
import TextField from "@mui/material/TextField";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type ChangeEvent, useRef, useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { api, type ApiError } from "../api/client";
import { useOrganization, useOrgLogo } from "../api/hooks";
import type { Organization } from "../api/types";
import { Card, PageHeader } from "../components/Card";
import { TitleBlock } from "../components/PrintSheet";
import { fmtDate, fmtDateTime } from "../lib/format";
import {
  ADDRESS_LINES, checkAddress, CONTACT_MAX, logoProblem, ORG_KINDS, organisationChanges, type OrganisationForm, organisationForm,
} from "../lib/organisation";
import { addressLine } from "../lib/print";
import { useTab } from "../shell/hooks";
import { useUi } from "../stores/ui";

/** After any change: the page's organisation, and the signed-in profile, whose copy the title bar and the print view read. */
function useOrgMutation<T>(fn: (input: T) => Promise<Organization>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (org) => {
      qc.setQueryData(["organization"], org);
      void qc.invalidateQueries({ queryKey: ["me"] });
    },
  });
}

/** The organisation's details and letterhead, as every report prints them (PLAT-017). The owner's page. */
export function OrganisationPage() {
  useTab("Organisation");
  const org = useOrganization();
  const logo = useOrgLogo(org.data?.logo_digest);
  const notify = useUi((s) => s.notify);
  const save = useOrgMutation((changes: Partial<OrganisationForm>) => api<Organization>("/organization", { method: "PATCH", body: changes }));
  const upload = useOrgMutation((file: File) => api<Organization>("/organization/logo", { method: "PUT", file }));
  const remove = useOrgMutation(() => api<Organization>("/organization/logo", { method: "DELETE" }));
  const input = useRef<HTMLInputElement>(null);

  if (org.error) return <div className="p-6 text-[var(--clp-bad)]" role="alert">{(org.error as Error).message}</div>;
  if (!org.data) return <div className="p-6 text-[var(--clp-ink-3)]">Loading the organisation</div>;
  const o = org.data;

  const pick = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // the same file can be chosen again after a refusal
    if (!file) return;
    const problem = logoProblem(file);
    if (problem) { notify(problem, "error"); return; }
    upload.mutate(file, {
      onSuccess: () => notify("Logo saved. Reports carry it from their next download.", "success"),
      onError: (err) => notify((err as ApiError).message, "error"),
    });
  };
  const busy = upload.isPending || remove.isPending;

  return (
    <div className="p-5 max-w-[1200px] mx-auto">
      <PageHeader title="Organisation" subtitle="The name, address and logo every report, schedule and estimate carries." />
      <div className="grid grid-cols-1 lg:grid-cols-[1fr_380px] gap-3 items-start">
        <div className="flex flex-col gap-3">
          <Card title="Details and letterhead">
            {/* starts afresh when the saved details change, not when the logo does: an edit in progress survives an upload */}
            <OrganisationDetails key={[o.name, o.kind, o.address, o.contact].join("\u0000")} org={o}
              onSave={(changes) => save.mutateAsync(changes).then(() => notify("Organisation saved. Reports carry it from their next download.", "success"))} />
          </Card>
          <Card title="On a report">
            <div className="p-4 flex flex-col gap-2">
              <div className="clp-paper p-3 rounded border border-[var(--clp-border)]">
                <TitleBlock meta={{
                  organisation: o.name, project: "Project name", job: "Job number", calculation: "RCC beam B1", client: "Client", revision: "R0",
                  designed: "Designer", checked: "Checker", date: fmtDate(new Date().toISOString()), logo: logo.data,
                  letterhead: addressLine(o.address, o.contact),
                }} />
              </div>
              <p className="m-0 text-[12px] text-[var(--clp-ink-3)]">
                The PDF and Word reports print this block at the top of every page, with the address and contact on a line at the foot. The
                bar schedules and estimates in Excel carry the name, address and contact at their top right.
              </p>
            </div>
          </Card>
        </div>
        <div className="flex flex-col gap-3">
          <Card title="Logo">
            <div className="p-4 flex flex-col gap-3 text-[13px]">
              <div className="clp-paper h-28 rounded border border-[var(--clp-border)] flex items-center justify-center p-3">
                {o.logo_digest
                  ? logo.data ? <img src={logo.data} alt={`Logo of ${o.name}`} className="max-h-full max-w-full object-contain" />
                    : <span className="text-[var(--clp-ink-3)]">{logo.isError ? "The logo could not be loaded." : "Loading the logo"}</span>
                  : <span className="text-[var(--clp-ink-3)]">No logo: the title block runs the full width.</span>}
              </div>
              <p className="m-0 text-[12px] text-[var(--clp-ink-3)]">
                PNG or JPEG, up to 2 MB. It prints within 30 by 17.6 mm, so a logo about twice as wide as it is tall fills the panel best;
                a transparent background suits the white page. It is stored as a PNG, scaled down to 1200 pixels at most.
              </p>
              <input ref={input} type="file" accept="image/png,image/jpeg" hidden onChange={pick} aria-label="Logo file" />
              <div className="flex gap-2">
                <Button variant="contained" startIcon={<UploadOutlined />} disabled={busy} onClick={() => input.current?.click()}>
                  {upload.isPending ? "Uploading" : o.logo_digest ? "Replace the logo" : "Upload a logo"}
                </Button>
                {o.logo_digest && (
                  <Button color="error" startIcon={<DeleteOutlined />} disabled={busy} onClick={() => {
                    if (window.confirm("Remove the logo? Reports downloaded from now on print without one.")) {
                      remove.mutate(undefined, {
                        onSuccess: () => notify("Logo removed", "success"),
                        onError: (err) => notify((err as ApiError).message, "error"),
                      });
                    }
                  }}>Remove</Button>
                )}
              </div>
            </div>
          </Card>
          <Card title="Record">
            <dl className="p-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-[13px]">
              <dt className="text-[var(--clp-ink-3)]">Registered</dt><dd className="m-0">{fmtDateTime(o.created_at)}</dd>
              <dt className="text-[var(--clp-ink-3)]">Last changed</dt><dd className="m-0">{fmtDateTime(o.updated_at)}</dd>
            </dl>
            <p className="px-4 pb-4 m-0 text-[12px] text-[var(--clp-ink-3)]">
              Every change, the logo included, is entered in the audit log. A report is printed with the letterhead as it is when it is
              downloaded, an earlier revision's included.
            </p>
          </Card>
        </div>
      </div>
    </div>
  );
}

/** The editable details; the page restarts it from the saved organisation after each save (its key). */
function OrganisationDetails({ org, onSave }: { org: Organization; onSave: (changes: Partial<OrganisationForm>) => Promise<unknown> }) {
  const [failure, setFailure] = useState("");
  const [saving, setSaving] = useState(false);
  const { register, control, handleSubmit, reset, setError, formState: { errors } } = useForm<OrganisationForm>({ defaultValues: organisationForm(org) });
  const changed = Object.keys(organisationChanges(org, { ...organisationForm(org), ...useWatch({ control }) })).length > 0;

  const submit = handleSubmit(async (f) => {
    setFailure("");
    setSaving(true);
    try {
      await onSave(organisationChanges(org, f));
    } catch (e) {
      const err = e as ApiError;
      for (const d of err.details ?? []) if (d.field) setError(d.field as keyof OrganisationForm, { message: d.message });
      setFailure(err.message);
    } finally {
      setSaving(false);
    }
  });

  return (
    <form onSubmit={submit} noValidate aria-label="Organisation details">
      <div className="p-4 grid grid-cols-1 md:grid-cols-2 gap-3">
        {failure && <Alert severity="error" className="md:col-span-2">{failure}</Alert>}
        <TextField label="Name" {...register("name", { validate: (v) => v.trim().length >= 2 || "Enter the organisation's name." })}
          error={!!errors.name} helperText={errors.name?.message ?? "As it appears in the title block"} />
        <Controller name="kind" control={control} render={({ field }) => (
          <TextField label="Type of organisation" select {...field}>{ORG_KINDS.map(([k, label]) => <MenuItem key={k} value={k}>{label}</MenuItem>)}</TextField>
        )} />
        <TextField label="Address" className="md:col-span-2" multiline minRows={3} {...register("address", { validate: checkAddress })}
          error={!!errors.address} helperText={errors.address?.message ?? `Up to ${ADDRESS_LINES} lines; the reports join them on one line`} />
        <TextField label="Contact" className="md:col-span-2" {...register("contact", {
          maxLength: { value: CONTACT_MAX, message: `Not more than ${CONTACT_MAX} characters.` },
        })} error={!!errors.contact} helperText={errors.contact?.message ?? "Telephone, email, website: one line"} />
      </div>
      <div className="flex justify-end gap-2 px-4 pb-4">
        {changed && <Button onClick={() => reset(organisationForm(org))}>Discard changes</Button>}
        <Button type="submit" variant="contained" disabled={!changed || saving}>Save changes</Button>
      </div>
    </form>
  );
}
