import type { PermissionInfo, RoleInfo, User } from "../api/types";

/** Custom roles (IDN-011), as the roles dialog shows them. The server decides; these mirror its rules so the dialog can show them before
 * saving: what a permission needs comes with it, and no one grants what they do not hold. */

/** The permissions with everything they need, repeatedly (each permission's `implies`). */
export function closure(codes: Iterable<string>, catalogue: PermissionInfo[]): Set<string> {
  const byCode = new Map(catalogue.map((p) => [p.code, p]));
  const out = new Set<string>();
  const todo = [...codes];
  while (todo.length) {
    const c = todo.pop()!;
    if (out.has(c) || !byCode.has(c)) continue;
    out.add(c);
    todo.push(...byCode.get(c)!.implies);
  }
  return out;
}

/** In the catalogue's order. */
export const ordered = (codes: Iterable<string>, catalogue: PermissionInfo[]) => {
  const held = new Set(codes);
  return catalogue.filter((p) => held.has(p.code)).map((p) => p.code);
};

/** The permission another ticked one needs, so it cannot be unticked on its own: its label, or null. */
export function neededBy(code: string, chosen: Set<string>, catalogue: PermissionInfo[]): string | null {
  for (const p of catalogue) {
    if (p.code !== code && chosen.has(p.code) && closure([p.code], catalogue).has(code)) return p.label;
  }
  return null;
}

/** The grantable permissions by group, in the catalogue's order. */
export function groups(catalogue: PermissionInfo[]): [string, PermissionInfo[]][] {
  const out = new Map<string, PermissionInfo[]>();
  for (const p of catalogue.filter((x) => x.grantable)) out.set(p.group, [...(out.get(p.group) ?? []), p]);
  return [...out];
}

/** The role a user holds, from the list of roles. */
export const roleOf = (u: Pick<User, "role">, roles: RoleInfo[]) => roles.find((r) => r.role === u.role);

/** Whether someone holding `mine` may change the account of `u`: not their own, and `u` may do nothing they may not. */
export function mayManage(u: User, meId: string | undefined, mine: string[], roles: RoleInfo[]): boolean {
  if (u.id === meId || !mine.includes("user:manage")) return false;
  const theirs = roleOf(u, roles)?.permissions ?? [];
  return theirs.every((p) => mine.includes(p));
}
