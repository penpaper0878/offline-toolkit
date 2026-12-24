import AddOutlined from "@mui/icons-material/AddOutlined";
import DeleteOutlined from "@mui/icons-material/DeleteOutlined";
import EditOutlined from "@mui/icons-material/EditOutlined";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Checkbox from "@mui/material/Checkbox";
import Chip from "@mui/material/Chip";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import FormControlLabel from "@mui/material/FormControlLabel";
import IconButton from "@mui/material/IconButton";
import MenuItem from "@mui/material/MenuItem";
import TextField from "@mui/material/TextField";
import Tooltip from "@mui/material/Tooltip";
import { useState } from "react";
import type { ApiError } from "../api/client";
import type { PermissionInfo, RoleInfo, RoleInput } from "../api/types";
import { closure, groups, neededBy, ordered } from "../lib/roles";
import { Card } from "./Card";

interface CardProps {
  roles: RoleInfo[];
  catalogue: PermissionInfo[];
  /** The reader's own permissions: who manages users defines roles, holding only their own permissions. */
  mine: string[];
  onCreate: (input: RoleInput) => Promise<unknown>;
  onUpdate: (id: string, input: RoleInput) => Promise<unknown>;
  onDelete: (role: RoleInfo) => Promise<unknown>;
}

/** The system roles and the organisation's own (IDN-011): what each may do and who holds it; who manages users defines more. */
export function RolesCard({ roles, catalogue, mine, onCreate, onUpdate, onDelete }: CardProps) {
  const [editing, setEditing] = useState<RoleInfo | "new" | null>(null);
  const manages = mine.includes("user:manage");
  const holders = (n: number) => (n === 0 ? "No one holds it" : n === 1 ? "1 person" : `${n} people`);
  return (
    <Card title="Roles" action={manages ? (
      <Button size="small" startIcon={<AddOutlined />} onClick={() => setEditing("new")}>New role</Button>) : undefined}>
      <ul className="m-0 p-0 list-none">
        {roles.map((r) => (
          <li key={r.role} className="px-3 py-2 border-b border-[var(--clp-border)] last:border-0">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-[12.5px]">{r.label}</span>
              {r.system ? <Chip size="small" label="System" variant="outlined" className="!h-5 !text-[11px]" />
                : <Chip size="small" label="Custom" variant="outlined" color="primary" className="!h-5 !text-[11px]" />}
              <span className="text-[11.5px] text-[var(--clp-ink-3)]">{holders(r.holders)}</span>
              {r.editable && (
                <span className="ml-auto whitespace-nowrap">
                  <Tooltip title="Edit"><IconButton size="small" aria-label={`Edit the role ${r.label}`} onClick={() => setEditing(r)}><EditOutlined fontSize="small" /></IconButton></Tooltip>
                  <Tooltip title={r.holders ? "Give its holders another role first" : "Delete"}><span>
                    <IconButton size="small" disabled={r.holders > 0} aria-label={`Delete the role ${r.label}`} onClick={() => {
                      if (window.confirm(`Delete the role ${r.label}? No one holds it.`)) void onDelete(r);
                    }}><DeleteOutlined fontSize="small" /></IconButton></span>
                  </Tooltip>
                </span>)}
            </div>
            {r.description && <div className="text-[12px] text-[var(--clp-ink-2)] mt-0.5">{r.description}</div>}
            <details className="mt-0.5">
              <summary className="cursor-pointer select-none text-[11.5px] text-[var(--clp-ink-3)]">
                {r.permissions.length === 1 ? "1 permission" : `${r.permissions.length} permissions`}
              </summary>
              <div className="mt-1 flex flex-wrap gap-1">
                {catalogue.filter((p) => r.permissions.includes(p.code)).map((p) => (
                  <code key={p.code} title={p.code} className="px-1.5 py-px rounded bg-[var(--clp-panel-2)] border border-[var(--clp-border)] text-[10.5px]">{p.label}</code>))}
              </div>
            </details>
          </li>
        ))}
      </ul>
      {editing && (
        <RoleDialog role={editing === "new" ? null : editing} roles={roles} catalogue={catalogue} mine={mine} onClose={() => setEditing(null)}
          onSave={(input) => (editing === "new" ? onCreate(input) : onUpdate(editing.role, input)).then(() => setEditing(null))} />)}
    </Card>
  );
}

interface DialogProps {
  role: RoleInfo | null;
  roles: RoleInfo[];
  catalogue: PermissionInfo[];
  mine: string[];
  onClose: () => void;
  onSave: (input: RoleInput) => Promise<unknown>;
}

/** A custom role: its name, what it is for, and its permissions by group. What a ticked permission needs is ticked with it; a permission
 * the reader does not hold cannot be given. A new role may start from another's permissions. */
export function RoleDialog({ role, roles, catalogue, mine, onClose, onSave }: DialogProps) {
  const [name, setName] = useState(role?.label ?? "");
  const [description, setDescription] = useState(role?.description ?? "");
  const [chosen, setChosen] = useState(() => new Set(role?.permissions ?? []));
  const [from, setFrom] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const held = closure(chosen, catalogue);
  const toggle = (code: string) => setChosen((was) => {
    const next = new Set(was);
    if (held.has(code)) {
      next.delete(code);
    } else {
      next.add(code);
    }
    return next;
  });
  const save = () => {
    setError("");
    setSaving(true);
    onSave({ name: name.trim(), description: description.trim(), permissions: ordered(held, catalogue) })
      .catch((e) => setError((e as ApiError).message)).finally(() => setSaving(false));
  };
  return (
    <Dialog open onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>{role ? `Edit the role ${role.label}` : "New role"}</DialogTitle>
      <DialogContent className="!pt-2 flex flex-col gap-3">
        {error && <Alert severity="error">{error}</Alert>}
        <TextField label="Name" value={name} onChange={(e) => setName(e.target.value)} autoFocus slotProps={{ htmlInput: { maxLength: 80 } }}
          helperText={role && role.holders ? `${role.holders === 1 ? "The person who holds it" : `The ${role.holders} people who hold it`} change with it at once.` : undefined} />
        <TextField label="What it is for" value={description} onChange={(e) => setDescription(e.target.value)} slotProps={{ htmlInput: { maxLength: 300 } }} />
        {!role && (
          <TextField label="Start from" select value={from} onChange={(e) => {
            const start = roles.find((r) => r.role === e.target.value);
            if (start) {
              setFrom(start.role);
              setChosen(new Set(start.permissions.filter((p) => mine.includes(p) && p !== "org:manage")));
            }
          }} helperText="Copies the permissions of a role you may give, to change from there.">
            {roles.filter((r) => r.assignable && r.role !== "owner").map((r) => <MenuItem key={r.role} value={r.role}>{r.label}</MenuItem>)}
          </TextField>)}
        {groups(catalogue).map(([group, perms]) => (
          <fieldset key={group} className="m-0 p-0 border-0" aria-label={group}>
            <legend className="text-[12px] font-semibold text-[var(--clp-ink-2)] mb-0.5">{group}</legend>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-3">
              {perms.map((p) => {
                const need = neededBy(p.code, chosen, catalogue);
                const notMine = !mine.includes(p.code);
                const why = notMine ? "Your own role does not allow this, so you cannot give it." : need ? `Needed by ${need.toLowerCase()}.` : p.description;
                return (
                  <Tooltip key={p.code} title={why} placement="top-start" describeChild>
                    <FormControlLabel className="!mr-0" control={<Checkbox size="small" checked={held.has(p.code)} disabled={notMine || !!need} onChange={() => toggle(p.code)} />}
                      label={<span className="text-[12.5px]">{p.label}</span>} />
                  </Tooltip>);
              })}
            </div>
          </fieldset>
        ))}
        <span className="text-[12px] text-[var(--clp-ink-3)]">Managing the organisation (its settings, letterhead and rules) is the owner's alone. A role holds only permissions you hold yourself.</span>
      </DialogContent>
      <DialogActions className="!px-5 !pb-4">
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={saving || name.trim().length < 2 || held.size === 0} onClick={save}>{role ? "Save role" : "Create role"}</Button>
      </DialogActions>
    </Dialog>
  );
}
