import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import type { ProjectAccess, ProjectMember, User } from "../api/types";
import { accessChange, accessSummary, managersLine, memberChoices } from "../lib/access";
import { ProjectAccessPanel } from "./ProjectAccess";

const LABELS: Record<string, string> = { owner: "Owner", admin: "Administrator", engineer: "Design engineer", reviewer: "Reviewer / checker",
  viewer: "Viewer", "r-pm": "Project manager" };
const user = (id: string, full_name: string, role: string, is_active = true): User => ({
  id, email: `${id}@sahyadri.example`, full_name, designation: "", role, role_label: LABELS[role], is_active, invited: false, last_login_at: null,
  created_at: "2026-04-01T09:00:00Z",
});
const member = (u: User): ProjectMember => ({ user_id: u.id, full_name: u.full_name, designation: u.designation, role: u.role, role_label: u.role_label,
  is_active: u.is_active });

const OWNER = user("o", "Asha Owner", "owner");
const ADMIN = user("a", "Admin User", "admin");
const ENGINEER = user("e", "Engineer User", "engineer");
const REVIEWER = user("r", "Reviewer User", "reviewer");
const LEFT = user("l", "Left Engineer", "engineer", false);
const GONE = user("g", "Gone Viewer", "viewer", false);
const PM = user("p", "Pia Manager", "r-pm");  // a custom role that chooses members (IDN-011)
const USERS = [OWNER, ADMIN, REVIEWER, ENGINEER, LEFT, GONE, PM];
const OPEN: ProjectAccess = { restricted: false, members: [], managers: [member(ADMIN), member(OWNER), member(PM)], can_manage: true };

describe("project access", () => {
  it("offers the active users who do not open every project, and keeps any member listed", () => {
    expect(memberChoices(USERS, OPEN).map((u) => u.id)).toEqual(["e", "r"]);
    expect(memberChoices(USERS, { ...OPEN, members: [member(LEFT)] }).map((u) => u.id)).toEqual(["e", "l", "r"]);
  });

  it("sends a change only when the setting differs, members in a fixed order", () => {
    const closed = { ...OPEN, restricted: true, members: [member(REVIEWER), member(ENGINEER)] };
    expect(accessChange(closed, true, ["e", "r"])).toBeNull();
    expect(accessChange(closed, true, ["r", "e", "e"])).toBeNull();
    expect(accessChange(closed, false, ["r", "e"])).toEqual({ restricted: false, members: ["e", "r"] });
    expect(accessChange(closed, true, ["e"])).toEqual({ restricted: true, members: ["e"] });
    expect(accessChange(OPEN, false, [])).toBeNull();
  });

  it("puts the setting in words", () => {
    expect(accessSummary(OPEN)).toBe("Everyone in the organisation opens this project, with their role.");
    expect(accessSummary({ ...OPEN, restricted: true })).toBe("Restricted, with no members: only those whose role chooses members open it.");
    expect(accessSummary({ ...OPEN, restricted: true, members: [member(ENGINEER), member(LEFT)] }))
      .toBe("Restricted to 2 members: Engineer User, Left Engineer (inactive).");
    expect(managersLine(OPEN)).toBe("Every project opens to those whose role chooses members: Admin User, Asha Owner, Pia Manager.");
  });
});

describe("project access panel", () => {
  it("restricts the project to the members ticked", async () => {
    const onSave = vi.fn().mockResolvedValue(undefined);
    render(<ProjectAccessPanel access={OPEN} users={USERS} onSave={onSave} />);
    const save = screen.getByRole("button", { name: "Save access" });
    expect(save).toBeDisabled();
    expect(screen.queryByRole("checkbox")).toBeNull();
    fireEvent.click(screen.getByLabelText("Members only"));
    expect(screen.getAllByRole("checkbox")).toHaveLength(2);
    expect(screen.getByText("With no members, only those whose role chooses members open this project.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", { name: "Engineer User Design engineer" }));
    expect(screen.queryByText(/With no members/)).toBeNull();
    fireEvent.click(save);
    await waitFor(() => expect(onSave).toHaveBeenCalledWith({ restricted: true, members: ["e"] }));
  });

  it("opens it again keeping the members, discards an edit, and shows a refusal", async () => {
    const onSave = vi.fn().mockRejectedValue(new ApiError(422, "invalid", "A member is not a user of this organisation."));
    const closed = { ...OPEN, restricted: true, members: [member(REVIEWER)] };
    render(<ProjectAccessPanel access={closed} users={USERS} onSave={onSave} />);
    expect(screen.getByRole("checkbox", { name: /Reviewer User/ })).toBeChecked();
    fireEvent.click(screen.getByRole("checkbox", { name: /Reviewer User/ }));
    fireEvent.click(screen.getByRole("button", { name: "Discard" }));
    expect(screen.getByRole("checkbox", { name: /Reviewer User/ })).toBeChecked();
    fireEvent.click(screen.getByLabelText("Everyone in the organisation"));
    fireEvent.click(screen.getByRole("button", { name: "Save access" }));
    await waitFor(() => expect(onSave).toHaveBeenCalledWith({ restricted: false, members: ["r"] }));
    expect(await screen.findByText("A member is not a user of this organisation.")).toBeInTheDocument();
  });

  it("shows the setting, without controls, to those who may not change it", () => {
    render(<ProjectAccessPanel access={{ ...OPEN, restricted: true, members: [member(ENGINEER)], can_manage: false }} onSave={vi.fn()} />);
    expect(screen.getByText("Restricted to one member: Engineer User.")).toBeInTheDocument();
    expect(screen.getByText("An owner or administrator changes who opens it.")).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByRole("radio")).toBeNull();
  });
});
