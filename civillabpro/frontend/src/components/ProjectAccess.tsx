import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Checkbox from "@mui/material/Checkbox";
import FormControlLabel from "@mui/material/FormControlLabel";
import Radio from "@mui/material/Radio";
import RadioGroup from "@mui/material/RadioGroup";
import { useState } from "react";
import type { ApiError } from "../api/client";
import type { ProjectAccess, ProjectAccessChange, User } from "../api/types";
import { accessChange, accessSummary, managersLine, memberChoices } from "../lib/access";
import { titleCase } from "../lib/format";

interface Props {
  access: ProjectAccess;
  /** The organisation's users, for a manager to choose members from; not needed to read the setting. */
  users?: User[];
  onSave: (change: ProjectAccessChange) => Promise<unknown>;
}

/** Who opens the project (IDN-010). Owners and administrators open it to the organisation or restrict it to members; everyone else
 * reads the setting. Remount (key) after a save to start from what was saved. */
export function ProjectAccessPanel({ access, users, onSave }: Props) {
  const [restricted, setRestricted] = useState(access.restricted);
  const [members, setMembers] = useState(() => new Set(access.members.map((m) => m.user_id)));
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const managers = managersLine(access);

  if (!access.can_manage) {
    return (
      <div className="p-4 flex flex-col gap-2 text-[13px]">
        <span>{accessSummary(access)}</span>
        {managers && <span className="text-[var(--clp-ink-3)] text-[12px]">{managers}</span>}
        <span className="text-[var(--clp-ink-3)] text-[12px]">An owner or administrator changes who opens it.</span>
      </div>
    );
  }

  const change = accessChange(access, restricted, members);
  const choices = memberChoices(users ?? [], access);
  const toggle = (id: string) => setMembers((was) => {
    const next = new Set(was);
    if (next.has(id)) next.delete(id); else next.add(id);
    return next;
  });
  const save = () => {
    if (!change) return;
    setSaving(true);
    setError("");
    onSave(change).catch((e) => setError((e as ApiError).message)).finally(() => setSaving(false));
  };

  return (
    <div className="p-4 flex flex-col gap-2 text-[13px]">
      <RadioGroup value={restricted ? "members" : "everyone"} onChange={(e) => setRestricted(e.target.value === "members")} aria-label="Who opens this project">
        <FormControlLabel value="everyone" control={<Radio size="small" />} label="Everyone in the organisation" />
        <FormControlLabel value="members" control={<Radio size="small" />} label="Members only" />
      </RadioGroup>
      {restricted && (
        <fieldset className="m-0 p-0 border-0 flex flex-col" aria-label="Members">
          <legend className="text-[12px] text-[var(--clp-ink-3)] mb-1">Members, each working with their role</legend>
          {users === undefined && <span className="text-[var(--clp-ink-3)]">Loading users</span>}
          {users !== undefined && choices.length === 0 && <span className="text-[var(--clp-ink-3)]">There are no other users to add. Add users first.</span>}
          {choices.map((u) => (
            <FormControlLabel key={u.id} control={<Checkbox size="small" checked={members.has(u.id)} onChange={() => toggle(u.id)} />}
              label={<span>{u.full_name} <span className="text-[var(--clp-ink-3)]">{titleCase(u.role)}{u.is_active ? "" : ", inactive"}</span></span>} />
          ))}
          {choices.every((u) => !members.has(u.id)) && users !== undefined && (
            <Alert severity="info" className="mt-1">With no members, only the owners and administrators open this project.</Alert>
          )}
        </fieldset>
      )}
      {managers && <span className="text-[var(--clp-ink-3)] text-[12px]">{managers}</span>}
      <span className="text-[var(--clp-ink-3)] text-[12px]">To anyone else a restricted project, its designs and its estimates are not found. Members are kept while the project is open.</span>
      {error && <Alert severity="error">{error}</Alert>}
      <div className="flex gap-2">
        <Button variant="contained" disabled={!change || saving} onClick={save}>Save access</Button>
        {change && <Button disabled={saving} onClick={() => { setRestricted(access.restricted); setMembers(new Set(access.members.map((m) => m.user_id))); setError(""); }}>Discard</Button>}
      </div>
    </div>
  );
}
