import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import type { PermissionInfo, RoleInfo, User } from "../api/types";
import { closure, groups, mayManage, neededBy, ordered } from "../lib/roles";
import { RoleDialog, RolesCard } from "./Roles";

const perm = (code: string, label: string, group: string, implies: string[] = [], grantable = true): PermissionInfo =>
  ({ code, label, group, description: `${label}.`, implies, grantable });
const CATALOGUE: PermissionInfo[] = [
  perm("org:manage", "Manage the organisation", "Organisation", [], false),
  perm("user:manage", "Manage users and roles", "Organisation"),
  perm("audit:read", "Read the audit trail", "Organisation"),
  perm("project:read", "Open projects", "Projects"),
  perm("design:read", "Read designs", "Designs", ["project:read"]),
  perm("design:write", "Design", "Designs", ["design:read"]),
  perm("design:approve", "Approve designs", "Designs", ["design:read"]),
];
const role = (key: string, label: string, permissions: string[], extra: Partial<RoleInfo> = {}): RoleInfo => ({
  role: key, id: extra.system === false ? key : null, label, description: "", permissions, system: true, holders: 0, assignable: true, editable: false, ...extra,
});
const OWNER = role("owner", "Owner", CATALOGUE.map((p) => p.code), { holders: 1, assignable: false });
const ADMIN_PERMS = CATALOGUE.map((p) => p.code).filter((c) => c !== "org:manage");
const ENGINEER = role("engineer", "Design engineer", ["project:read", "design:read", "design:write"], { holders: 2 });
const DRAUGHT = role("r-1", "Draughtsman", ["project:read", "design:read", "design:write"],
  { system: false, holders: 1, editable: true, description: "Drawings and bar schedules" });
const SPARE = role("r-2", "Checker", ["project:read", "design:read", "design:approve"], { system: false, editable: true });
const ROLES = [OWNER, ENGINEER, DRAUGHT, SPARE];

const user = (id: string, role: string): User => ({
  id, email: `${id}@sahyadri.example`, full_name: id, designation: "", role, role_label: role, is_active: true, invited: false, last_login_at: null,
  created_at: "2026-04-01T09:00:00Z",
});

describe("role rules", () => {
  it("brings what a permission needs, in the catalogue's order", () => {
    expect([...closure(["design:write"], CATALOGUE)].sort()).toEqual(["design:read", "design:write", "project:read"]);
    expect(closure(["nonsense"], CATALOGUE).size).toBe(0);
    expect(ordered(["design:read", "user:manage", "project:read"], CATALOGUE)).toEqual(["user:manage", "project:read", "design:read"]);
    expect(neededBy("design:read", new Set(["design:write"]), CATALOGUE)).toBe("Design");
    expect(neededBy("project:read", new Set(["design:write"]), CATALOGUE)).toBe("Design");  // through reading designs
    expect(neededBy("project:read", new Set(["design:read"]), CATALOGUE)).toBe("Read designs");
    expect(neededBy("design:write", new Set(["design:write"]), CATALOGUE)).toBeNull();
    expect(groups(CATALOGUE).map(([g, ps]) => [g, ps.length])).toEqual([["Organisation", 2], ["Projects", 1], ["Designs", 3]]);
  });

  it("lets one change only the accounts that may do nothing more than oneself", () => {
    expect(mayManage(user("e", "engineer"), "me", ADMIN_PERMS, ROLES)).toBe(true);
    expect(mayManage(user("o", "owner"), "me", ADMIN_PERMS, ROLES)).toBe(false);
    expect(mayManage(user("me", "engineer"), "me", ADMIN_PERMS, ROLES)).toBe(false);
    expect(mayManage(user("c", "r-2"), "me", ["user:manage", "project:read", "design:read", "design:write"], ROLES)).toBe(false);
    expect(mayManage(user("e", "engineer"), "me", ENGINEER.permissions, ROLES)).toBe(false);
  });
});

describe("roles card", () => {
  const props = { roles: ROLES, catalogue: CATALOGUE, mine: ADMIN_PERMS, onCreate: vi.fn(), onUpdate: vi.fn(), onDelete: vi.fn() };

  it("lists the roles with who holds them, and edits and deletes only the organisation's own", () => {
    render(<RolesCard {...props} />);
    expect(screen.getByText("Drawings and bar schedules")).toBeInTheDocument();
    expect(screen.getByText("2 people")).toBeInTheDocument();
    expect(screen.getAllByText("System")).toHaveLength(2);
    expect(screen.getByText("3 permissions", { selector: "li:nth-child(2) summary" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit the role Design engineer" })).toBeNull();
    expect(screen.getByRole("button", { name: "Delete the role Draughtsman" })).toBeDisabled();  // someone holds it
    expect(screen.getByRole("button", { name: "Delete the role Checker" })).toBeEnabled();
  });

  it("offers no new role to someone who does not manage users", () => {
    render(<RolesCard {...props} mine={ENGINEER.permissions} roles={[OWNER, ENGINEER]} />);
    expect(screen.queryByRole("button", { name: "New role" })).toBeNull();
  });

  it("defines a role from another's permissions, with what they need", async () => {
    const onCreate = vi.fn().mockResolvedValue(undefined);
    render(<RolesCard {...props} onCreate={onCreate} />);
    fireEvent.click(screen.getByRole("button", { name: "New role" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("checkbox", { name: "Manage users and roles" })).not.toBeChecked();
    expect(within(dialog).queryByRole("checkbox", { name: "Manage the organisation" })).toBeNull();  // the owner's alone
    fireEvent.change(within(dialog).getByLabelText("Name"), { target: { value: "Senior checker" } });
    fireEvent.mouseDown(within(dialog).getByRole("combobox", { name: "Start from" }));
    expect(screen.queryByRole("option", { name: "Owner" })).toBeNull();
    fireEvent.click(screen.getByRole("option", { name: "Checker" }));
    expect(within(dialog).getByRole("checkbox", { name: "Approve designs" })).toBeChecked();
    expect(within(dialog).getByRole("checkbox", { name: "Design" })).not.toBeChecked();
    expect(within(dialog).getByRole("checkbox", { name: "Read designs" })).toBeChecked();
    expect(within(dialog).getByRole("checkbox", { name: "Read designs" })).toBeDisabled();  // approving needs it
    expect(within(dialog).getByRole("checkbox", { name: "Open projects" })).toBeDisabled();
    fireEvent.click(within(dialog).getByRole("checkbox", { name: "Read the audit trail" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Create role" }));
    await waitFor(() => expect(onCreate).toHaveBeenCalledWith({ name: "Senior checker", description: "",
      permissions: ["audit:read", "project:read", "design:read", "design:approve"] }));
  });
});

describe("role dialog", () => {
  it("does not let one give what one does not hold, and shows a refusal", async () => {
    const onSave = vi.fn().mockRejectedValue(new ApiError(422, "invalid", "There is a role called Draughtsman already: choose another name."));
    render(<RoleDialog role={DRAUGHT} roles={ROLES} catalogue={CATALOGUE} mine={["user:manage", ...ENGINEER.permissions]} onClose={vi.fn()} onSave={onSave} />);
    expect(screen.getByText("The person who holds it change with it at once.")).toBeInTheDocument();
    expect(screen.queryByLabelText("Start from")).toBeNull();
    expect(screen.getByRole("checkbox", { name: "Approve designs" })).toBeDisabled();
    expect(screen.getByRole("checkbox", { name: "Design" })).toBeChecked();
    fireEvent.click(screen.getByRole("checkbox", { name: "Design" }));
    expect(screen.getByRole("checkbox", { name: "Read designs" })).toBeEnabled();  // nothing ticked needs it now
    fireEvent.click(screen.getByRole("button", { name: "Save role" }));
    await waitFor(() => expect(onSave).toHaveBeenCalledWith({ name: "Draughtsman", description: "Drawings and bar schedules",
      permissions: ["project:read", "design:read"] }));
    expect(await screen.findByText("There is a role called Draughtsman already: choose another name.")).toBeInTheDocument();
  });
});
