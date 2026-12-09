# Module note: project settings (UI-010)

Built 7 December 2026; released in 0.9.0 on 9 December 2026. A project's details could be set only when it was created: the API accepted changes, but the client offered only the status. The project settings page edits every detail, and it is now the one place a project is deleted from.

| Item | State |
|---|---|
| UI-010 edit project details; project settings page | done |

## The page

`/projects/{id}/settings`, opened by **Project settings** on the project page.

* **Details**: job number, type, name, client, location, state or union territory, status, start and end dates, description. **Save changes** is enabled once a field differs from the project as loaded, and sends only the fields that differ (texts trimmed, a blank date as null). A refusal from the server is shown at the top and against its field. Without `project:write` the form is read only and says so.
* **Record**: when the project was created and last changed, its designs and estimates.
* **Delete project** (needs `project:delete`): says what goes with it (designs and their revisions, estimates with their measurements and bills) and asks for confirmation. The button left the project page's header, which now carries **Project settings** in its place.

The project page shows the period ("01 Apr 2026 to 31 Dec 2026", "From ...", "Until ...") and the description under its header when they are set.

## The update endpoint

`PATCH /api/v1/projects/{id}` (`project:write`) is unchanged in shape. What it now does:

| Case | Result |
|---|---|
| Job number sent | may be changed; trimmed; unique in the organisation regardless of case, this project excepted (409 "Job number ... is already in use.") |
| `null` for the job number, name, type or status | 422 "The ... cannot be removed; leave it out to keep it." Before, a null reached the database. |
| `null` for client, location, state or description | cleared to an empty text |
| Dates | the end checked against the start, each taken as sent or as stored |
| Nothing differs | no change and no audit entry |
| A change | one `project.updated` entry; its detail holds each changed field as `old -> new`; the summary names the old job number when it changed |

Reports, schedules and drawings read the job number when they are produced, so they carry a new number from their next download; issued PDFs already downloaded keep the old one.

## Tests

* API (`tests/api/test_projects.py`): every field edited, the job number unique against another project and free to change case on its own, nulls refused and cleared, an invalid job number, the end checked against the stored start, the audit entries and none for a save that changes nothing. Another organisation's project stays "not found" (`tests/api/test_rbac.py`).
* API (`tests/api/test_bills.py`): deleting a project removes its estimates, their revisions, measurement book entries and bills, as the page says.
* Client (`src/components/ProjectSettingsForm.test.tsx`, 6): the changes sent, the period in words, the checks before saving, the server's refusal against its field, read only.
* Walkthrough: after creating the project, opens its settings, changes the client, the start date and the description, saves, and finds them on the project page.
