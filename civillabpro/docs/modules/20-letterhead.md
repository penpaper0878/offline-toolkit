# Module note: the organisation's letterhead on reports (PLAT-017)

Built 7 December 2026; released in 0.9.0 on 9 December 2026. An organisation keeps its address, a contact line and a logo. Every report, schedule and estimate it prints carries them.

| Item | State |
|---|---|
| PLAT-017 organisation branding on reports (logo, address, title block) | done |

## Where it is

* **Organisation page** (`/admin/organisation`): in the sidebar and in Ctrl K, for the owner. It has:
  * **Details and letterhead:** the name, the type, the address (up to four lines) and the contact line (telephone, email, website).
  * **Logo:** upload, replace or remove.
  * **On a report:** a preview of the title block as the reports print it.
  * **Record:** when the organisation was registered and last changed.
* **Who may change it:** the owner alone (`org:manage`). An administrator manages people, not the organisation, as with the database backup. Everyone in the organisation reads it.
* **API:**
  * `GET /api/v1/organization` (anyone signed in) and `PATCH /api/v1/organization` (the owner). Only the fields sent change. The name and type cannot be removed; the address and contact clear to empty.
  * `GET /api/v1/organization/logo`: the stored PNG, with an `ETag` of its digest, answering 304 to `If-None-Match`. It is 404 when there is no logo.
  * `PUT /api/v1/organization/logo`: the request body is the image, PNG or JPEG, at most 2 MB. `DELETE /api/v1/organization/logo` removes it.
  * `GET /auth/me` carries the organisation with its letterhead, so the client has it from sign-in.
* **Audit log:** every change is entered (`organization.updated`, naming the fields; `organization.logo_set`; `organization.logo_removed`), with each field as it was and as it is.

## What the documents show

| Document | Logo | Address and contact |
|---|---|---|
| Calculation report, PDF, every element, current and earlier revisions | a 34 mm panel at the left of the title block, on every page | one line above the footer, on every page |
| Calculation report, Word | the same panel, a cell down the three rows of the header's title block | a paragraph above the footer line |
| Estimate, measurement book, bills, comparative statement (PDF) | as the calculation report: they share its title block | as the calculation report |
| Bar bending schedule and estimate (Excel) | none | the name, address and contact as the first rows at the top right (column I of the schedule, G of the abstract) |
| The browser print of a calculation (UI-012) | the same panel | a line under the title block |
| Drawing (DXF) | none: the drawing has no title block | none |

* **Address line:** the address's lines are joined with commas, then the contact follows after a bar: `4th floor, Shanti Arcade, Near Kalawad Road, Rajkot 360005  |  +91 281 255 0000, office@sahyadri.example`. A long line is cut, ending in a full stop.
* **Logo size:** the logo prints within 30 by 17.6 mm in the PDF (15 mm high in Word), centred, its proportions kept. A logo about twice as wide as tall fills the panel. The file holds the picture once, however many pages show it.
* **No logo:** the title block runs the full width, as before. With no address or contact, there is no extra line, so a report without a letterhead is unchanged.
* **Excel:** the sheets get no picture. A picture floating over cells that people edit and re-sort gets in the way. The schedule's rows and columns stay where they were.

## The logo as stored

`app/modules/identity/logo.py` checks and normalises every upload. The organisation then holds one PNG, which every report reads.

* **Accepted:** PNG or JPEG, at most 2 MB. The size is checked from the declared length and again as the body arrives.
* **Refused:**
  * any other format, a damaged file, or a side under 16 pixels;
  * an image of more than 40 million pixels, refused before it is decoded, so a small file cannot unpack into gigabytes.
* **Redrawn as a PNG:**
  * a photograph's orientation is applied, and transparency is kept;
  * it is scaled down to at most 1200 pixels a side, which is 300 dpi over 100 mm, more than any title block prints;
  * nothing but the pixels survives, metadata included.
* **Stored** in `organizations.logo`, deferred so that loading the signed-in user does not load the picture. Its SHA-256 goes in `logo_digest`. The client fetches the logo once per digest, as a data URL, for the print view and the page.

## Decisions

D46: the letterhead is the organisation's current one, applied whenever a document is printed. It is not part of a revision's record: an earlier revision's report shows today's logo and address, as it already showed today's organisation name. A letterhead identifies who issues the paper, not what the calculation said; keeping a copy per revision would make a changed address print the old one on every reissue.

## Tests

* **Unit, `tests/unit/test_letterhead.py` (14 tests):**
  * the stored PNG and its digest; transparency kept; a large logo scaled down; a sideways photograph turned upright;
  * refusals: not an image, a GIF, too small, too many pixels, damaged, over 2 MB;
  * the address line, and the logo's fit in its box;
  * the PDF: the logo's position and size on every page, one picture in the file, the boxes after the panel, the address line on every page, and an unchanged report without a letterhead;
  * the Word header's four columns, the merged logo cell, the picture and the address paragraph, and three columns without a logo;
  * the schedule's letterhead cells, with the schedule where it was.
* **API, `tests/api/test_organization.py` (3 tests):**
  * the owner edits and everyone reads; trimming and line ends; the audit entries;
  * the refusals, including every other role;
  * the logo uploaded from a JPEG, served as a PNG with its ETag and 304, refused when not an image, empty or too large, and removed;
  * every report carrying the letterhead: the PDF and Word reports, current and of a revision, the schedule, and an estimate's PDF and Excel;
  * another organisation seeing none of it.
* **Client:**
  * the print view's logo panel and address line, present and absent;
  * the form's changes as the server keeps them, the address and file checks, and the address line.
* **Browser walkthrough:**
  * the owner fills in the address and contact and uploads a logo the browser draws;
  * the page's preview shows them;
  * the beam's PDF report carries the picture, and the browser print shows the logo in its title block.
* **Reviewed by eye:** the beam's PDF and Word reports with a logo and address, in LibreOffice, and the browser print.
