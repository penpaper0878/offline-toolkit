# Module note: custom roles (IDN-011)

Built 24 December 2026; released in 0.13.0 on 1 January 2027. Before this, everyone in an organisation held one of five system roles fixed in code: owner, administrator, design engineer, reviewer / checker and viewer. An office whose people do not fit them (a draughtsman who designs but does not delete, a site checker who passes bills and keeps the document register but approves no designs, a project manager who chooses who opens each project) had to give a wider role than the work needed. Now an organisation defines its own roles, as named sets of the same permissions, and gives them to people beside the system roles.

| Item | State |
|---|---|
| IDN-011 custom roles per organisation | done (24 December 2026), D91, migration 0015 |

## What a person sees

* **Users and roles** has a **Roles** card in place of "What each role may do". It lists the five system roles, then the organisation's own by name. Each shows what it is for, how many people hold it, and its permissions under a fold ("9 permissions"), by name ("Approve designs"), each with its code (`design:approve`) on hover.
* **New role** (for those who manage users) opens a dialog with:
  * a name, and what the role is for;
  * **Start from**, which copies the permissions of a role they may give;
  * the permissions in five groups (Organisation, Projects, Designs, Estimates, Standards, Files and documents) as ticks.
* **What a permission needs is ticked with it.** For example, **Design** ticks **Read designs**, which ticks **Open projects**. A needed permission cannot be unticked while what needs it is ticked; its tooltip says what needs it.
* **No one gives what they do not hold.** A permission the person's own role lacks cannot be ticked; its tooltip says so. **Manage the organisation** is not offered: it stays the owner's alone.
* **Each person's role** is chosen from a list that holds the roles one may give: the system roles and the organisation's own, wherever every permission of the role is one's own. Invitations and new users take the same list.
* **Editing a role** changes it at once for everyone who holds it: the next page they open asks the server again. The dialog says how many people that is.
* **Deleting a role** is offered once no one holds it (inactive accounts count); until then the button says to give its holders another role first.
* **Accounts one may change.** The users table locks the accounts of anyone who may do something the reader may not: an administrator does not change an owner's account, and someone who manages users but cannot approve designs does not change a reviewer's. Nobody changes their own account, or the role they hold.
* **Who opens every project.** That is anyone whose role chooses members (`project:access`), a custom role included. The project's access card lists them by name, leaves them out of the members to tick, and says "only those whose role chooses members" where it said "the owners and administrators".
* **The role's name** shows in the status bar, the account menu, the account page, the users table and the project's access card ("Pia Manager, Project manager").

## Rules

* **A role is a set of permissions, kept closed.** Each permission names what it needs (`domain/roles.py`, `CATALOGUE`); a role holds everything its permissions need, repeatedly.
  * A write, delete, approval or issue needs its read: `design:write`, `design:delete` and `design:approve` need `design:read`; `estimate:write`, `estimate:issue` and `rates:manage` need `estimate:read`; `standards:manage` and `standards:note` need `standards:read`.
  * Every project-level permission needs `project:read`: the design and estimate reads, the project's writes, files and documents.
  * The five system roles are already closed. A test holds them so, and holds the catalogue equal to the permissions the endpoints ask for.
* **`org:manage` is the owner's alone.** A custom role cannot hold it. One stored by an edit of the database is ignored when a user's permissions are resolved. So an owner is made only by the owner role, and only an owner makes an owner.
* **No one grants what they do not hold.** This applies to giving a role (creating a user, inviting one, changing someone's role), defining a role, and changing or deleting one: every permission of that role must be one of the actor's own. Changing someone's account in any way (their role, deactivating them, a password link, resetting their two-factor sign-in) needs every permission of theirs to be one of the actor's. This is the old owner rule stated for every role; the owner's own messages are kept ("Only an owner can make someone an owner.").
* **No one changes their own permissions.** The role one holds is changed or deleted by someone else who manages users (409). An owner who removed `user:manage` from their own role would otherwise lock themselves out.
* **A name** is 2 to 80 characters, spaces collapsed, and unique in the organisation ignoring case. It may not repeat a system role's name or code ("Administrator", "admin") or "custom". A role needs at least one permission; an unknown code is refused.
* **What a user may do is resolved on every request** from their role as stored (`permissions_of_user`). The access token carries no permissions, so an edited role, a role given or taken, or a role deleted takes effect at the user's next request.
* **Another organisation's role is "Role not found."**, as any other record. Giving it to someone, editing it and deleting it are all refused so.
* **Audit trail:**
  * `role.created` and `role.deleted`;
  * `role.updated`, saying what was added and removed in words ("Role Draughtsman updated: now may read estimates") and any rename;
  * `user.created`, `user.invited` and `user.updated`, naming the role by its label ("User Dev Patel updated: role Draughtsman to Viewer").

## API

| Route | Who |
|---|---|
| `GET /users/roles`: the system roles, then the organisation's own by name: `{role, id, label, description, permissions, system, holders, assignable, editable}` | anyone signed in |
| `GET /users/permissions`: the catalogue `{code, label, group, description, implies, grantable}` | anyone signed in |
| `POST /users/roles` `{name, description, permissions}`: the role, its permissions closed | user:manage, holding them all |
| `PATCH /users/roles/{id}` `{name?, description?, permissions?}` | user:manage, holding the role's permissions before and after; not one's own |
| `DELETE /users/roles/{id}`: 204, or 409 while anyone holds it | user:manage, holding its permissions; not one's own |

`role` in `POST /users`, `POST /users/invitations` and `PATCH /users/{id}` is a system role's code or the id of one of the organisation's roles. Users, `GET /auth/me` and a project's members and managers carry `role` (that key) and `role_label`. `GET /auth/me`'s `permissions` are the user's own, a custom role's included. A script that sends `"role": "engineer"` keeps working.

## Decisions

* **D91: custom roles are named sets of the code's permissions, closed under what each needs, never holding `org:manage`, given only by someone who holds all of them, and resolved on every request.**
  * The endpoints already asked for a permission and never for a role (D8), so no endpoint changed: four call sites that read the role string now ask the user (`permissions.can`).
  * The permission catalogue stays in code. A new permission comes with the feature that checks it.
  * A role is stored as a row of `roles` with its permissions as a list. `users.role` keeps the system code, or `custom` with `users.custom_role_id`, so every existing user and every existing check of `role == "owner"` stand as they were.
  * The rule "no one grants what they do not hold" replaces "only an owner makes an owner" in every place that changed or gave a role, so a custom role with `user:manage` cannot be used to give more than its holder has.
  * The role's key is not cascaded or set null. A role held is not deleted, so no one is left without permissions by accident.
* **Not built:** a role per project (a member works with their organisation role in every project, IDN-010), permissions narrower than the code's (one estimate, one kind of design), and a role's history beyond the audit trail.

## How it is built

* `backend/app/modules/identity/domain/roles.py`: pure. The catalogue (code, label, group, description, what it needs), `GRANTABLE`, `closure`, `ordered`, `role_problems`, `beyond` (what one holds that another does not), `labels`.
* `identity/permissions.py`:
  * `ROLE_DESCRIPTIONS`;
  * `CUSTOM`;
  * `custom_permissions` (closed, without `org:manage`), `permissions_of_user`, `can`, `role_key`, `role_label`.
* `identity/roles.py`:
  * the service: `list_roles`, `permission_catalogue`, `create_role`, `update_role`, `delete_role`;
  * `resolve`, a key to a role the actor may give, with `Assignment.apply`;
  * `check_may_manage`, the account rule.
* `identity/audit.py`: the audit writer, moved out of `service.py` (which still exports it), so the roles service and the user service do not import each other.
* `identity/models.py`: `CustomRole` (`roles`); `User.custom_role_id`, `custom_role` (joined), `role_key`, `role_label`.
* `service.py`, `links.py` and `twofactor.py`: creating, inviting, updating, password links and the two-factor reset through `roles.resolve` and `roles.check_may_manage`. `core/deps.py`, `projects/access.py`, `standards/service.py` and `transfer/service.py` ask `can(user, ...)`.
* Migration `0015_custom_roles.py`: `roles`, `users.custom_role_id` (indexed, a foreign key without cascade). Downgrading gives those who held a custom role the viewer's role.
* Client:
  * `components/Roles.tsx`: `RolesCard`, `RoleDialog`;
  * `lib/roles.ts`: the closure, what needs a permission, the groups, `mayManage`;
  * `UsersPage.tsx`: the card, the role lists by `assignable`, accounts locked by `mayManage`;
  * `lib/access.ts`: members to tick leave out the managers the server lists;
  * the role's label in `StatusBar.tsx`, `Ribbon.tsx`, `AccountPage.tsx` and `ProjectAccess.tsx`;
  * `usePermissions`; `roles` refreshed after any change.

## Validation

* **Unit** (`tests/unit/test_custom_roles.py`, 16 tests):
  * the catalogue equal to the code's permissions, the system roles closed, what each permission needs grantable;
  * the closure, transitive, unknown codes dropped, the catalogue's order;
  * the name and permission checks (twelve cases: length, spaces, a taken name in any case, a system role's label and code, unknown permissions, `org:manage`, none);
  * what one holds beyond another, in words;
  * a user's permissions resolved from a system role, a custom role, a custom role carrying `org:manage`, a role gone, an unknown role; the key and the label.
* **API** (`tests/api/test_roles.py`, 5 tests):
  * a role defined, closed and given; `me` with its permissions and label;
  * the permissions deciding: a project opens, an estimate does not, no project created;
  * an edit taking effect at once; the holders counted;
  * deletion refused while held, allowed once not;
  * the audit trail's words;
  * the checks: duplicate names in any case, a system role's label, `org:manage`, an unknown permission, none; the catalogue for everyone; an engineer refused;
  * no one granting what they do not hold, with a coordinator who manages users but approves nothing:
    * a reviewer's role refused to them, in a user or an invitation;
    * an approver's role refused; a narrower role defined, then renamed;
    * their own role theirs to neither change nor delete;
    * an engineer's account, password link and two-factor reset refused;
    * a wider role neither changed nor deleted by them;
  * an administrator giving a wide custom role but not the owner's, not changing an owner's account; the last owner kept;
  * another organisation: the role not found to give, change or delete, the same name its own, an unknown key refused;
  * a custom role with `project:access` opening a restricted project, listed among the managers with its label.
* **Existing tests**: every identity, invitation, access, two-factor and RBAC test passes unchanged, but for the audit text of an invitation, which now names the role by its label.
* **Client** (`components/Roles.test.tsx`, 6 tests): the closure, what needs a permission (directly and through another), the groups, `mayManage`; the card (descriptions, holders, system roles not editable, deletion offered only when no one holds the role, no New role without `user:manage`); a role started from another's, what it needs ticked and fixed, the owner's permission not offered, the permissions sent closed in order; editing with a permission one lacks disabled, a needed one freed once nothing needs it, a refusal shown. `ProjectAccess.test.tsx` gains a custom role among the managers and the role's label on the members.
* **Walkthrough**, with the reviewer signed in in another browser:
  * the reviewer's project page has no **Register document**;
  * the owner makes **Site checker** from **Reviewer / checker**, unticks **Approve designs** (**Read designs** stays) and ticks **Register documents**;
  * the owner gives Site checker to the reviewer: the card counts one person and the audit trail says so;
  * the reviewer's page, reloaded, offers **Register document** and the status bar names **Site checker**;
  * the owner gives back **Reviewer / checker** and deletes the role, and the reviewer's page loses the button again.
