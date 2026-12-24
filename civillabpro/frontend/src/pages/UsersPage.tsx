import ContentCopyOutlined from "@mui/icons-material/ContentCopyOutlined";
import ForwardToInboxOutlined from "@mui/icons-material/ForwardToInboxOutlined";
import PersonAddAltOutlined from "@mui/icons-material/PersonAddAltOutlined";
import PhonelinkEraseOutlined from "@mui/icons-material/PhonelinkEraseOutlined";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Chip from "@mui/material/Chip";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import FormControlLabel from "@mui/material/FormControlLabel";
import IconButton from "@mui/material/IconButton";
import MenuItem from "@mui/material/MenuItem";
import Radio from "@mui/material/Radio";
import RadioGroup from "@mui/material/RadioGroup";
import Switch from "@mui/material/Switch";
import TextField from "@mui/material/TextField";
import Tooltip from "@mui/material/Tooltip";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { api, type ApiError } from "../api/client";
import { useInvalidatingMutation, usePermissions, useRoles, useUsers } from "../api/hooks";
import type { InvitationOut, LinkOut, RoleInfo, RoleInput, User } from "../api/types";
import { Card, PageHeader } from "../components/Card";
import { RolesCard } from "../components/Roles";
import { fmtDateTime, timeAgo } from "../lib/format";
import { linkOutcome } from "../lib/links";
import { mayManage } from "../lib/roles";
import { useTab } from "../shell/hooks";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";

interface Form { full_name: string; email: string; designation: string; role: string; password: string }
/** A link just made for someone: mailed, or shown here to hand over (IDN-014). */
interface Handover { title: string; who: string; out: LinkOut }
interface AuditRow { id: string; user_name: string; action: string; summary: string; created_at: string }

export function UsersPage() {
  useTab("Users and roles");
  const me = useAuth((s) => s.me);
  const notify = useUi((s) => s.notify);
  const users = useUsers();
  const roles = useRoles();
  const catalogue = usePermissions();
  const audit = useQuery({ queryKey: ["users", "audit"], queryFn: () => api<AuditRow[]>("/users/audit?limit=40") });
  const [open, setOpen] = useState(false);
  // An invitation lets the person choose their own password; a temporary password is the way without links.
  const [how, setHow] = useState<"invite" | "password">("invite");
  const [handover, setHandover] = useState<Handover | null>(null);
  const [failure, setFailure] = useState("");
  const { register, handleSubmit, setError, reset, formState: { errors } } = useForm<Form>({ defaultValues: { role: "engineer", designation: "" } });
  const fail = (e: unknown) => notify((e as ApiError).message, "error");
  const create = useInvalidatingMutation((f: Form) => api<User>("/users", { method: "POST", body: f }));
  const invite = useInvalidatingMutation(({ full_name, email, designation, role }: Form) =>
    api<InvitationOut>("/users/invitations", { method: "POST", body: { full_name, email, designation, role } }));
  const sendLink = useInvalidatingMutation((u: User) => api<LinkOut>(`/users/${u.id}/password-link`, { method: "POST" }));
  const resetTwoFactor = useInvalidatingMutation((u: User) => api<User>(`/users/${u.id}/two-factor/reset`, { method: "POST" }));
  const update = useInvalidatingMutation(({ id, ...body }: { id: string; role?: string; is_active?: boolean }) => api<User>(`/users/${id}`, { method: "PATCH", body }));
  const createRole = useInvalidatingMutation((input: RoleInput) => api<RoleInfo>("/users/roles", { method: "POST", body: input }));
  const updateRole = useInvalidatingMutation(({ id, ...input }: RoleInput & { id: string }) => api<RoleInfo>(`/users/roles/${id}`, { method: "PATCH", body: input }));
  const deleteRole = useInvalidatingMutation((r: RoleInfo) => api<void>(`/users/roles/${r.role}`, { method: "DELETE" }));
  const allRoles = roles.data ?? [];
  // the roles one may give: one manages users and holds every permission of the role (an owner's, only an owner)
  const assignable = allRoles.filter((r) => r.assignable);
  const mine = me?.permissions ?? [];

  const onError = (e: unknown) => {
    const err = e as ApiError;
    for (const d of err.details ?? []) if (d.field) setError(d.field as keyof Form, { message: d.message });
    setFailure(err.message);
  };
  const submit = handleSubmit((f) => {
    setFailure("");
    if (how === "invite") {
      invite.mutate(f, {
        onSuccess: (out) => { reset(); setOpen(false); setHandover({ title: `${out.user.full_name} is invited`, who: out.user.full_name, out }); },
        onError,
      });
    } else {
      create.mutate(f, { onSuccess: (u) => { notify(`${u.full_name} added`, "success"); reset(); setOpen(false); }, onError });
    }
  });
  const resend = (u: User) => sendLink.mutate(u, {
    onSuccess: (out) => setHandover({ title: u.invited ? `Invitation for ${u.full_name}` : `Password link for ${u.full_name}`, who: u.full_name, out }),
    onError: fail,
  });
  const copy = async (link: string) => {
    try { await navigator.clipboard.writeText(link); notify("Link copied", "success"); }
    catch { notify("The link could not be copied here: select it and press Ctrl C.", "info"); }
  };

  return (
    <div className="p-5 max-w-[1400px] mx-auto">
      <PageHeader title="Users and roles" subtitle={`Access to ${me?.organization.name ?? "the organisation"} is by role, the system's or the organisation's own; every change is recorded in the audit trail.`}>
        <Button variant="contained" startIcon={<PersonAddAltOutlined />} disabled={!mine.includes("user:manage")} onClick={() => { setFailure(""); setOpen(true); }}>Invite user</Button>
      </PageHeader>
      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)] gap-3">
        <Card title="People">
          <div className="overflow-x-auto">
            <table className="w-full text-[13px] border-collapse">
              <thead>
                <tr className="text-left text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                  <th className="py-2 px-3 font-semibold">Name</th><th className="py-2 px-2 font-semibold">Email</th><th className="py-2 px-2 font-semibold">Role</th>
                  <th className="py-2 px-2 font-semibold">Last sign-in</th><th className="py-2 px-2 font-semibold text-right">Active</th><th className="py-2 px-3"><span className="sr-only">Links</span></th>
                </tr>
              </thead>
              <tbody>
                {(users.data ?? []).map((u) => {
                  const locked = !mayManage(u, me?.id, mine, allRoles);
                  return (
                    <tr key={u.id} className="border-b border-[var(--clp-border)] last:border-0">
                      <td className="py-1.5 px-3 font-semibold">
                        {u.full_name}{u.designation && <span className="font-normal text-[var(--clp-ink-3)]">, {u.designation}</span>}
                        {u.invited && <Chip size="small" label="Invited" variant="outlined" color="warning" className="!ml-2 !h-5 !text-[11px]" />}
                        {u.single_sign_on && (
                          <Tooltip title="Has signed in through the organisation's provider (single sign-on)">
                            <Chip size="small" label="SSO" variant="outlined" color="info" className="!ml-2 !h-5 !text-[11px]" />
                          </Tooltip>)}
                        {u.two_factor && <Chip size="small" label="Two-factor" variant="outlined" color="success" className="!ml-2 !h-5 !text-[11px]" />}
                        {!u.two_factor && me?.organization.require_two_factor && u.is_active && (
                          <Tooltip title="The organisation requires two factors: set up at the next sign-in">
                            <Chip size="small" label="Two-factor not set up" variant="outlined" color="warning" className="!ml-2 !h-5 !text-[11px]" />
                          </Tooltip>)}
                      </td>
                      <td className="py-1.5 px-2 text-[var(--clp-ink-2)]">{u.email}</td>
                      <td className="py-1.5 px-2">
                        <TextField select value={u.role} disabled={locked} onChange={(e) => update.mutate({ id: u.id, role: e.target.value }, { onError: fail })} sx={{ width: 190 }} slotProps={{ htmlInput: { "aria-label": `Role of ${u.full_name}` } }}>
                          {allRoles.filter((r) => r.assignable || r.role === u.role).map((r) => <MenuItem key={r.role} value={r.role}>{r.label}</MenuItem>)}
                          {!allRoles.some((r) => r.role === u.role) && <MenuItem value={u.role}>{u.role_label}</MenuItem>}
                        </TextField>
                      </td>
                      <td className="py-1.5 px-2 text-[var(--clp-ink-2)] whitespace-nowrap">{u.invited ? "Not yet joined" : u.last_login_at ? fmtDateTime(u.last_login_at) : "Never"}</td>
                      <td className="py-1.5 px-2 text-right"><Switch size="small" checked={u.is_active} disabled={locked} onChange={(e) => update.mutate({ id: u.id, is_active: e.target.checked }, { onError: fail })} slotProps={{ input: { "aria-label": `${u.full_name} active` } }} /></td>
                      <td className="py-1.5 px-3 text-right whitespace-nowrap">
                        {u.two_factor && (
                          <Tooltip title="Reset two-factor sign-in, for a lost phone"><span>
                            <IconButton size="small" disabled={locked || resetTwoFactor.isPending} aria-label={`Reset the two-factor sign-in of ${u.full_name}`} onClick={() => {
                              if (window.confirm(`Turn off the two-factor sign-in of ${u.full_name}? Do this only when they have lost both the phone and their recovery codes. Their sessions end; they sign in with the password and can set it up again.`)) {
                                resetTwoFactor.mutate(u, { onSuccess: () => notify(`Two-factor sign-in of ${u.full_name} reset`, "success"), onError: fail });
                              }
                            }}><PhonelinkEraseOutlined fontSize="small" /></IconButton></span>
                          </Tooltip>)}
                        <Tooltip title={u.invited ? "Send the invitation again" : "Send a link to set a new password"}>
                          <span>
                            <IconButton size="small" disabled={locked || !u.is_active || sendLink.isPending} onClick={() => resend(u)}
                              aria-label={u.invited ? `Send the invitation to ${u.full_name} again` : `Send ${u.full_name} a password link`}>
                              <ForwardToInboxOutlined fontSize="small" />
                            </IconButton>
                          </span>
                        </Tooltip>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
        <RolesCard roles={allRoles} catalogue={catalogue.data ?? []} mine={mine}
          onCreate={(input) => createRole.mutateAsync(input).then((r) => notify(`Role ${r.label} created`, "success"))}
          onUpdate={(id, input) => updateRole.mutateAsync({ id, ...input }).then((r) => notify(`Role ${r.label} saved`, "success"))}
          onDelete={(r) => deleteRole.mutateAsync(r).then(() => notify(`Role ${r.label} deleted`, "success"), fail)} />
      </div>
      <Card title="Audit trail" className="mt-3">
        <ul className="m-0 p-0 list-none max-h-[280px] overflow-y-auto">
          {(audit.data ?? []).map((a) => (
            <li key={a.id} className="grid grid-cols-[150px_180px_minmax(0,1fr)] gap-3 px-3 py-1.5 border-b border-[var(--clp-border)] last:border-0 text-[12.5px]">
              <span className="text-[var(--clp-ink-3)]" title={fmtDateTime(a.created_at)}>{timeAgo(a.created_at)}</span>
              <span className="truncate">{a.user_name}</span>
              <span className="truncate">{a.summary} <code className="text-[10.5px] text-[var(--clp-ink-3)]">{a.action}</code></span>
            </li>
          ))}
        </ul>
      </Card>

      <Dialog open={open} onClose={() => setOpen(false)} maxWidth="xs" fullWidth>
        <form onSubmit={submit} noValidate>
          <DialogTitle>Invite user</DialogTitle>
          <DialogContent className="!pt-2 flex flex-col gap-3">
            {failure && <Alert severity="error">{failure}</Alert>}
            <RadioGroup value={how} onChange={(e) => setHow(e.target.value as "invite" | "password")} aria-label="How they sign in the first time">
              <FormControlLabel value="invite" control={<Radio size="small" />} label="Send an invitation: they choose their own password" />
              <FormControlLabel value="password" control={<Radio size="small" />} label="Set a temporary password and tell them" />
            </RadioGroup>
            <TextField label="Full name" autoFocus {...register("full_name", { required: "Enter the name.", minLength: { value: 2, message: "Enter the name." } })} error={!!errors.full_name} helperText={errors.full_name?.message} />
            <TextField label="Email" type="email" {...register("email", { required: "Enter the email.", pattern: { value: /^\S+@\S+\.\S+$/, message: "Enter a valid email address." } })} error={!!errors.email} helperText={errors.email?.message} />
            <TextField label="Designation" {...register("designation")} />
            <TextField label="Role" select defaultValue="engineer" {...register("role")}>{assignable.map((r) => <MenuItem key={r.role} value={r.role}>{r.label}</MenuItem>)}</TextField>
            {how === "password" && (
              <TextField label="Temporary password" type="password" autoComplete="new-password" {...register("password", { required: "Enter a password.", minLength: { value: 10, message: "At least 10 characters, with a letter and a digit." } })}
                error={!!errors.password} helperText={errors.password?.message ?? "At least 10 characters, with a letter and a digit. Ask the user to change it."} />
            )}
          </DialogContent>
          <DialogActions className="!px-5 !pb-4">
            <Button onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" variant="contained" disabled={create.isPending || invite.isPending}>{how === "invite" ? "Invite" : "Add user"}</Button>
          </DialogActions>
        </form>
      </Dialog>

      <Dialog open={!!handover} onClose={() => setHandover(null)} maxWidth="sm" fullWidth>
        {handover && <HandoverView handover={handover} onCopy={copy} />}
        <DialogActions className="!px-5 !pb-4"><Button variant="contained" onClick={() => setHandover(null)}>Done</Button></DialogActions>
      </Dialog>
    </div>
  );
}

/** The outcome of a new link: mailed, or the link itself with why it was not mailed, to copy and hand over. */
function HandoverView({ handover, onCopy }: { handover: Handover; onCopy: (link: string) => void }) {
  const { severity, text } = linkOutcome(handover.out, handover.who);
  const link = handover.out.link;
  return (
    <>
      <DialogTitle>{handover.title}</DialogTitle>
      <DialogContent className="!pt-2 flex flex-col gap-3">
        <Alert severity={severity}>{text}</Alert>
        {link && (
          <div className="flex items-start gap-2">
            <TextField label="Link" value={link} fullWidth multiline size="small" onFocus={(e) => e.target.select()}
              slotProps={{ htmlInput: { readOnly: true, spellCheck: false, className: "!font-mono !text-[12px]" } }} />
            <Button variant="outlined" startIcon={<ContentCopyOutlined />} onClick={() => onCopy(link)} className="!mt-0.5 shrink-0">Copy</Button>
          </div>
        )}
        {link && <p className="m-0 text-[12.5px] text-[var(--clp-ink-2)]">Anyone holding the link can set the password, so share it only with the person. A newer link ends this one.</p>}
      </DialogContent>
    </>
  );
}
