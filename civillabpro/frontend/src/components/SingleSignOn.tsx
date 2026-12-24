import ContentCopyOutlined from "@mui/icons-material/ContentCopyOutlined";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import MenuItem from "@mui/material/MenuItem";
import Switch from "@mui/material/Switch";
import TextField from "@mui/material/TextField";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type ApiError } from "../api/client";
import { useRoles } from "../api/hooks";
import type { SsoInput, SsoSettings, SsoTest } from "../api/types";
import { fmtDateTime } from "../lib/format";
import { draftOf, parseDomains, type SsoDraft, ssoInput } from "../lib/sso";
import { useUi } from "../stores/ui";
import { Card } from "./Card";

/** Single sign-on with the organisation's OpenID Connect provider (IDN-013): the owner's settings on the Organisation page. */
export function SingleSignOnCard() {
  const settings = useQuery({ queryKey: ["sso"], queryFn: () => api<SsoSettings>("/organization/sso") });
  if (settings.error) return <Card title="Single sign-on"><p className="p-4 m-0 text-[var(--clp-bad)]" role="alert">{(settings.error as Error).message}</p></Card>;
  if (!settings.data) return <Card title="Single sign-on"><p className="p-4 m-0 text-[var(--clp-ink-3)]">Loading</p></Card>;
  // starts afresh from what is saved after each save
  return <SingleSignOnForm key={settings.data.updated_at ?? "new"} saved={settings.data} />;
}

function SingleSignOnForm({ saved }: { saved: SsoSettings }) {
  const qc = useQueryClient();
  const notify = useUi((s) => s.notify);
  const roles = useRoles();
  const [d, setD] = useState<SsoDraft>(() => draftOf(saved));
  const [failure, setFailure] = useState("");
  const [tested, setTested] = useState<SsoTest | null>(null);
  const set = (change: Partial<SsoDraft>) => setD((x) => ({ ...x, ...change }));
  const save = useMutation({
    mutationFn: (input: SsoInput) => api<SsoSettings>("/organization/sso", { method: "PUT", body: input }),
    onSuccess: (out) => {
      qc.setQueryData(["sso"], out);
      void qc.invalidateQueries({ queryKey: ["auth-options"] });
      notify(out.enabled ? `Single sign-on is on for ${out.domains.join(", ")}` : "Single sign-on settings saved; it is off", "success");
    },
    onError: (e) => setFailure((e as ApiError).message),
  });
  const test = useMutation({
    mutationFn: (issuer: string) => api<SsoTest>("/organization/sso/test", { method: "POST", body: { issuer } }),
    onMutate: () => { setTested(null); setFailure(""); },
    onSuccess: setTested,
    onError: (e) => setFailure((e as ApiError).message),
  });
  const choices = (roles.data ?? []).filter((r) => r.role !== "owner" && (r.assignable || r.role === d.default_role));
  const copy = async () => {
    try { await navigator.clipboard.writeText(saved.redirect_uri); notify("Redirect URI copied", "success"); }
    catch { notify("Select the address and copy it", "info"); }
  };
  const domains = parseDomains(d.domains);

  return (
    <Card title="Single sign-on">
      <form className="p-4 grid grid-cols-1 md:grid-cols-2 gap-3 text-[13px]" aria-label="Single sign-on" noValidate
        onSubmit={(e) => { e.preventDefault(); setFailure(""); save.mutate(ssoInput(d)); }}>
        <p className="m-0 md:col-span-2 text-[var(--clp-ink-2)]">
          People at your email domains sign in through your organisation's OpenID Connect provider (Microsoft Entra ID, Google Workspace,
          Keycloak, Okta and others) instead of a password here. Register CivilLabPro at the provider as a web application with this
          redirect URI, then fill in what the provider gives.
        </p>
        <div className="md:col-span-2 flex items-center gap-2 rounded border border-[var(--clp-border)] px-3 py-2">
          <span className="text-[var(--clp-ink-3)]">Redirect URI</span>
          <code className="font-mono text-[12px] break-all">{saved.redirect_uri}</code>
          <Button size="small" className="ml-auto shrink-0" startIcon={<ContentCopyOutlined />} onClick={() => void copy()}>Copy</Button>
        </div>
        {failure && <Alert severity="error" className="md:col-span-2">{failure}</Alert>}
        {tested && (
          <Alert severity="success" className="md:col-span-2">
            The provider answers: {tested.signing_keys} signing {tested.signing_keys === 1 ? "key" : "keys"}, sign-in at {tested.authorization_endpoint}
            {tested.pkce ? "." : ". It does not list PKCE (S256): CivilLabPro sends it anyway, as the provider may ignore it."}
          </Alert>
        )}
        <TextField label="Provider" value={d.provider_name} onChange={(e) => set({ provider_name: e.target.value })} slotProps={{ htmlInput: { maxLength: 80 } }}
          helperText="Its name, as people know it: “Sahyadri Microsoft 365”" />
        <TextField label="Issuer" value={d.issuer} onChange={(e) => set({ issuer: e.target.value })} required
          helperText="As the provider names it, such as https://login.microsoftonline.com/<tenant>/v2.0" />
        <TextField label="Client ID" value={d.client_id} onChange={(e) => set({ client_id: e.target.value })} required />
        <div className="flex flex-col gap-1">
          <TextField label="Client secret" type="password" autoComplete="new-password" value={d.secret} disabled={d.clearSecret}
            onChange={(e) => set({ secret: e.target.value })}
            helperText={saved.client_secret_set ? "Saved, and never shown again. Type a new one to replace it." : "Empty for a public client: PKCE alone."} />
          {saved.client_secret_set && (
            <label className="flex items-center gap-1 text-[12px] text-[var(--clp-ink-2)]">
              <input type="checkbox" checked={d.clearSecret} onChange={(e) => set({ clearSecret: e.target.checked, secret: "" })} />
              Remove the saved secret
            </label>
          )}
        </div>
        <TextField label="Email domains" multiline minRows={2} value={d.domains} onChange={(e) => set({ domains: e.target.value })} required
          helperText={domains.length ? `${domains.length === 1 ? "Signs in" : "Sign in"} people at ${domains.join(", ")}` : "One per line, such as sahyadri.in: the organisation's own, not gmail.com"} />
        <div className="flex flex-col gap-2">
          <label className="flex items-start gap-2">
            <Switch checked={d.create_accounts} onChange={(e) => set({ create_accounts: e.target.checked })} slotProps={{ input: { "aria-label": "Make accounts at sign-in" } }} />
            <span className="pt-2">Make an account for someone at these domains who has none</span>
          </label>
          {d.create_accounts && (
            <TextField select label="Their role" value={choices.some((r) => r.role === d.default_role) ? d.default_role : ""} onChange={(e) => set({ default_role: e.target.value })}>
              {choices.map((r) => <MenuItem key={r.role} value={r.role}>{r.label}</MenuItem>)}
            </TextField>
          )}
          {!d.create_accounts && <p className="m-0 text-[12px] text-[var(--clp-ink-3)]">Off: only those you invite or add sign in this way.</p>}
        </div>
        <label className="md:col-span-2 flex items-start gap-2">
          <Switch checked={d.enabled} onChange={(e) => set({ enabled: e.target.checked })} slotProps={{ input: { "aria-label": "Single sign-on on" } }} />
          <span className="pt-2">
            <b>On</b>: the sign-in page offers single sign-on. Passwords still work, and an account with two-factor sign-in (or your
            organisation's rule) is still asked for its code.
          </span>
        </label>
        <div className="md:col-span-2 flex items-center gap-2">
          <span className="text-[12px] text-[var(--clp-ink-3)]">{saved.updated_at ? `Last changed ${fmtDateTime(saved.updated_at)}` : "Not set up"}</span>
          <Button className="ml-auto" variant="outlined" disabled={!d.issuer.trim() || test.isPending} onClick={() => test.mutate(d.issuer.trim())}>
            {test.isPending ? "Testing" : "Test the provider"}
          </Button>
          <Button type="submit" variant="contained" disabled={save.isPending}>Save</Button>
        </div>
      </form>
    </Card>
  );
}
