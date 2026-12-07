import type { ProjectAccess, ProjectAccessChange, ProjectMember, Role, User } from "../api/types";

/** The roles that open every project and decide who opens a restricted one (`project:access`). */
export const MANAGER_ROLES: readonly Role[] = ["owner", "admin"];

/** The users a manager may tick as members: the active users who do not already open every project, and anyone who is a member now
 * (an inactive member stays listed so they can be taken off). By name. */
export function memberChoices(users: User[], access: ProjectAccess): User[] {
  const members = new Set(access.members.map((m) => m.user_id));
  return users
    .filter((u) => members.has(u.id) || (u.is_active && !MANAGER_ROLES.includes(u.role)))
    .sort((a, b) => a.full_name.localeCompare(b.full_name));
}

/** The setting to send, or null when it is the one saved. The members are sent as ticked even while the project is open, so they are
 * kept for when it is restricted again. */
export function accessChange(access: ProjectAccess, restricted: boolean, members: Iterable<string>): ProjectAccessChange | null {
  const wanted = [...new Set(members)].sort();
  const was = access.members.map((m) => m.user_id).sort();
  if (restricted === access.restricted && wanted.length === was.length && wanted.every((id, i) => id === was[i])) return null;
  return { restricted, members: wanted };
}

const names = (people: ProjectMember[]) => people.map((m) => m.full_name + (m.is_active ? "" : " (inactive)")).join(", ");

/** Who opens the project, in words. */
export function accessSummary(access: ProjectAccess): string {
  if (!access.restricted) return "Everyone in the organisation opens this project, with their role.";
  if (access.members.length === 0) return "Restricted, with no members: only the owners and administrators open it.";
  return `Restricted to ${access.members.length === 1 ? "one member" : `${access.members.length} members`}: ${names(access.members)}.`;
}

export const managersLine = (access: ProjectAccess) =>
  access.managers.length ? `Owners and administrators open every project: ${names(access.managers)}.` : "";
