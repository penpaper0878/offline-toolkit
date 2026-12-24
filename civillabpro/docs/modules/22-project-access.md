# Module note: per-project membership (IDN-010)

Built 7 December 2026; released in 0.9.0 on 9 December 2026. A project can be restricted to its members. Restriction is opt-in, so an open project keeps the behaviour it had before. Everyone else in the organisation finds nothing of a restricted project, exactly as they find nothing of another organisation's.

| Item | State |
|---|---|
| IDN-010 per-project membership | done |

## What it does

* **Open or restricted.** A project is open by default. Everyone in the organisation opens an open project and works in it with their role, as before.
* **Who opens a restricted project.**
  * Its members, each working with their organisation role. A viewer who is a member reads and does not write.
  * The owners and administrators, who open every project.
* **Everyone else** finds nothing of it. It is missing from:
  * the projects list, and the cross-project estimates list;
  * the dashboard's counts, recent designs and activity, and search;
  * the audit trail, and the designs a clause's page lists as citing it.

  Every route reached by the id of the project or of anything in it answers "not found". The answer is exactly the one for an id that does not exist: the project, its designs, revisions and documents, its estimates, measurement book, bills and exports.
* **Who changes it.**
  * Only owners and administrators, through the new permission `project:access`, on the project's settings page (the Access card).
  * Anyone who opens the project can read who has access.
  * A member may only be a user of the organisation.
  * The member list is replaced as a whole on each save, and members are kept while the project is open. Restricting it again restores them.
* **Audit.** A change is entered as `project.access_changed`, with:
  * a summary such as `Access to SC-2026-014: members only, 1 members`;
  * a detail recording the restriction as was -> is, and the names of the members added and removed.

  A save that changes nothing writes no entry.
* **The audit trail follows access.**
  * Every entry about a project, a design or an estimate (its measurement book and bills included) now records its project.
  * A reader sees the entries of the projects they open, and the entries of no project (users, the organisation, schedules of rates, the standards library).
  * Migration 0009 fills in the project of the existing entries. An entry whose design or estimate was deleted since keeps none and stays readable by everyone who reads the audit trail, as it was.
* **Transfer.** A project archive does not carry the restriction or the members, because the members are users of the exporting installation. An imported project arrives open. A non-member cannot export a restricted project.
* **Client.**
  * The Access card on the project settings page lets a manager choose Everyone in the organisation or Members only, and tick members from the organisation's active users. The owners and administrators are listed apart, because they open every project anyway.
  * Restricting with no members warns that only the owners and administrators will open the project.
  * For anyone else the card describes the setting in words, without controls.
  * A lock marks a restricted project in the projects list, and "Members only" appears in its header.

## How it is built

* **One place decides** (`backend/app/modules/projects/access.py`):
  * `manages_access(user)`: the role holds `project:access`.
  * `hidden_projects(user)`: a subquery of the organisation's restricted projects the user is not a member of, or `None` for a manager.
  * `visible(user, project_id_column)`: a condition for a query.
  * `audit_visible(user)`: the same condition on the audit log, letting entries of no project through.
  * `can_open(db, user, project)` and `can_open_id`: for one record.
* **Services ask for the viewer, not the organisation.**
  * `get_project`, `get_design`, `get_estimate`, and the measurement book's and bills' lookups now take the user, and check the organisation and then access.
  * Every list, count and search adds `visible(...)`.
  * The structural service keeps `design_in_project(db, org_id, project_id, design_id)` for the estimate's design links. An estimate is opened only by those who may open its project, which is the design's project.
* **Tables** (migration 0009):
  * `projects.restricted` (boolean, false);
  * `project_members` (project, user, who added them, when), with cascades from both projects and users;
  * `audit_log.project_id` (indexed). It has no foreign key, because an entry outlives its project.
* **Permissions.** `project:access` is held by owners and administrators. Endpoints: `GET /projects/{id}/access` (anyone who opens the project) and `PUT /projects/{id}/access` (`project:access`).

## A migration fault found on the way: SQLite table rebuilds and foreign keys

The first version of migration 0009 gave the new column the default `sa.false()`. On SQLite, Alembic's batch mode cannot add a column whose default is an expression in place, so it rebuilt `projects`: it copied the table, dropped the old one and renamed the copy. The application turns SQLite's foreign keys on for every connection, so dropping the old table cascaded. **It deleted every design, revision, estimate, measurement and bill of every project.** The migration test caught it as missing rows.

Two fixes, the second to stop it happening again:

1. The default is the constant `"0"`, which SQLite adds in place (PostgreSQL reads `'0'` as false).
2. `alembic/env.py` turns foreign keys off on SQLite for the length of a migration, which is what SQLite's own documentation prescribes for altering a table. Before committing, it runs `PRAGMA foreign_key_check` and refuses to commit a migration that left a reference pointing nowhere. The pragma is committed before Alembic's transaction begins, because SQLite ignores it inside a transaction.

`test_a_table_rebuilt_on_sqlite_keeps_the_rows_that_refer_to_it` rebuilds `projects` under a design. It fails when the pragma is switched back on.

## Tests

* `tests/api/test_project_access.py` (7):
  * **The route walk.** It walks every route of the OpenAPI document that takes a project, design, estimate, entry or bill id, with every method. For three non-members (an engineer, the reviewer and the viewer), each answer is the answer for random ids, never a success. For the member, every read answers as it does for the owner. Nothing the non-members tried changed anything.
    * It catches a leak. With the access check taken out of `get_design`, or out of the bill lookup, it fails on that route.
  * Lists, counts, search, the dashboard and the audit trail leave the project out for non-members and keep it for the member and the managers.
  * A clause's page lists only the designs the reader may open.
  * A member works with their role; a viewer member reads only; a member reads the setting and cannot change it.
  * Only managers change access. Members must be of the organisation; an unknown id or another organisation's user is refused and changes nothing. Another organisation's project is not found. An unchanged setting records nothing.
  * Opening the project again restores everyone and keeps the members; a removed member is named and loses the project.
  * An exported restricted project imports open; an inactive member stays listed, marked so.
* `tests/api/test_migrations.py`:
  * 0009 names the project of earlier audit entries;
  * the rebuild test above.
* `tests/api/test_rbac.py`: `project:access` belongs to owners and administrators only.
* Client: `src/components/ProjectAccess.test.tsx` (6). It covers the member choices, the change sent, the words, restricting with ticked members, opening again with the members kept, Discard, a refusal shown, and the read-only view.
* Browser walkthrough: the owner restricts the project to no members, and the reviewer's projects list goes empty. The project's header says "Members only". The owner opens it again and the reviewer finds it.

## Left for later

* IDN-011 custom roles per organisation: done (note 47). A custom role with `project:access` opens every project and chooses members, as an owner or administrator does; the access card lists such people by name.
* A per-project role (a reviewer on one project, a viewer on another) is not part of this. Members act with their organisation role, and a role per membership would be a column on `project_members`.
