# CivilLabPro OS: software architecture

Status: version 0.3 (platform core and four structural engines, beam, column, slab and isolated footing, are built; see [ROADMAP.md](ROADMAP.md)).
This document describes the whole platform. Sections say which parts exist today and which are designed but not yet built.

## 1. What the system is

One application for the work an Indian civil engineering organisation does: design to Indian codes, estimation against schedules of rates, laboratory testing, GIS, project control and document issue. Today that work is split across separate analysis packages, CAD, spreadsheets and paper. The platform replaces the switching with one project record that every module reads and writes.

Users: design consultants, contractors, government departments (PHED, water boards, municipal corporations, R&B), NABL laboratories, universities and students.

Three properties drive every decision below:

1. **Engineering results must be checkable.** A calculation is a list of lines, each citing its clause, and a list of limits, each with a verdict. Nothing is computed out of sight.
2. **One codebase, four ways to run it.** A web deployment, a PWA, and a desktop install on Windows and Linux that works without a network.
3. **Eleven modules, built one at a time, must not collide.** Module boundaries are enforced by tests, not by convention.

## 2. System context

```mermaid
flowchart LR
    subgraph People
        E[Design engineer]
        R[Reviewer / checker]
        A[Administrator]
        S[Site and lab staff]
    end
    subgraph CivilLabPro OS
        W[Web client<br/>React, PWA, Electron shell]
        API[API<br/>FastAPI]
        K[Engineering kernel<br/>pure Python]
        DB[(PostgreSQL + PostGIS<br/>or SQLite offline)]
        Q[Job queue<br/>Redis + Celery]
        F[(Object storage<br/>reports, drawings, uploads)]
    end
    X1[CAD: DXF / DWG]
    X2[EPANET, WaterGEMS]
    X3[GIS: Shapefile, GeoJSON, KML]
    X4[LLM provider]
    E & R & A & S --> W --> API
    API --> K
    API --> DB
    API --> Q --> K
    API --> F
    API <--> X1 & X2 & X3
    API --> X4
```

Built today: web client, API, engineering kernel, database (both engines), DXF export, file storage (a folder or an S3-compatible bucket). Designed, not built: job queue, the other integrations.

## 3. Architecture style

A **modular monolith** with clean-architecture layering inside each module.

Why a monolith: the modules share one transactional record (a project and what hangs from it), the team is small, and the desktop install must run as one process. Why modular: each module must be buildable and replaceable alone, and a module that later needs its own scaling (network solvers, the AI assistant) can be lifted out along a boundary that already exists.

### 3.1 Layers

```
            +---------------------------------------------------------+
  outside   |  router.py (HTTP)   exports/ (PDF, XLSX, DXF)   models.py |   frameworks
            +---------------------------------------------------------+
  use cases |  service.py: validate, call the domain, persist, audit    |   application
            +---------------------------------------------------------+
  inside    |  domain/: inputs, design rules, results                   |   pure Python
            |  app/engineering/: code rules, calc sheet, drawing model  |   pure Python
            +---------------------------------------------------------+
```

Dependencies point inwards only. `tests/unit/test_architecture.py` fails the build if:

* anything under `app/engineering/` or `app/modules/*/domain/` imports FastAPI, Starlette, SQLAlchemy, Alembic or an export library;
* the kernel imports a module, or a module's domain imports another module. One exception: the design registry (`structural/domain/registry.py`) imports the other disciplines' domains, since it is every discipline's list of elements (D93); a test checks that no other domain file does.

Pydantic is allowed in the domain: it is the value-object and validation library, and its JSON schema is what the client builds the input form from.

### 3.2 Bounded contexts

| Context | Owns | State |
|---|---|---|
| identity | organisations, users, sessions, roles, audit trail | built |
| projects | project register (the aggregate every module references) | built |
| structural | member designs, revisions (history, comparison of any two), approval, reports | built: beams, columns, slabs, footings |
| dashboard | read models and search across contexts (queries only) | built |
| transfer | project archives (export, import) and the database backup | built |
| standards | register of standards, clause index (the engines' citations and the organisation's entries), search, notes, bookmarks | built (0.8.0; Ctrl K search, amendments in the import and export, status check reminders at 0.9.0) |
| estimation | schedules of rates, rate analyses, estimates (measurement, design quantities, abstract), measurement book, running account and final bills | built (0.8.0) |
| water | demand, networks, reservoirs, pumping, treatment; its engines are elements of the design registry (3.3), saved and issued by the structural context | built: population forecast (WAT-001), water demand (WAT-002), transmission main (WAT-010; the hydraulics kernel `app/engineering/hydraulics.py`), service reservoir (WAT-020), intake well (WAT-021), distribution network (WAT-030; the network kernel `app/engineering/network.py`), read from an EPANET file and written as one (WAT-040, the registry's file formats), pump selection (WAT-050; the pumping kernel `app/engineering/pumping.py`, a form's fields taken from saved designs), water treatment plant (WAT-060; the unit processes kernel `app/engineering/unit_processes.py`, one element for the whole plant, D100), extended period simulation (WAT-041; the kernel `app/engineering/extended_period.py`, EPANET's method for pumps, valves, tanks and controls, an element of its own beside the distribution network with its own EPANET file format, D101); the plant's other units designed |
| sewerage | sewer networks, manholes, pumping stations, STP process design, reuse; its engines are elements of the design registry (3.3), as water's are | built: sewer network (SEW-001; the kernels `app/engineering/sewers.py`, a circular sewer running part full, and `app/engineering/cpheeo_sewerage.py`, the manual's values), manhole schedule and the network's quantities (SEW-002; the kernel `app/engineering/is4111.py`), sewage pumping station (SEW-020; the water elements' pump kernel `app/engineering/pumping.py` and surge in `app/engineering/hydraulics.py`), sewage treatment plant by the activated sludge process (SEW-010; the kernels `app/engineering/activated_sludge.py`, the process's kinetics, oxygen and air, and `app/engineering/discharge.py`, the standards notified for sewage treatment plants, with the water treatment plant's `app/engineering/unit_processes.py`); other processes, the sludge and reuse designed |
| highway | pavement, geometry, drainage, road inventory | designed |
| lims | samples, tests, NABL reports, verification | designed |
| gis | layers, features, utility networks | designed |
| pm | schedule, resources, DPR, RFI, quality, safety, documents | designed |
| assistant | retrieval over standards, calculation review, drafting | designed |

Contexts talk through application services and IDs, never through each other's tables. Two exceptions are sanctioned. The dashboard context is read-only by definition. The transfer context copies a project's rows as they are, which no other context's service offers on purpose: going through the structural service would recalculate and revise every design (D35). A context that later owns project data adds its own section to the project archive: estimation did (format version 2), its design links remapped to the imported designs. Estimation reads designs only through the structural service (`list_designs`), for the quantities their results report. The standards library finds the designs citing a clause through the structural service too (`designs_mentioning`). A test (`test_contexts_reach_each_others_tables_only_through_services`) fails when a context imports another's models outside these exceptions; the identity models (the user, who is every service's actor) are shared, and the project register's count of designs per project is the one recorded read.

### 3.3 The element registry (how a module grows without new plumbing)

`app/modules/structural/domain/registry.py` maps an element type to its input model and design function. Everything outside the domain is written against the registry:

* one calculate endpoint, `POST /structural/{element_type}/calculate`;
* one table, `structural_designs`, holding inputs and results as documents;
* one PDF, Word, Excel and DXF exporter, reading the generic result;
* one workspace screen, whose property grid is generated from the input model's JSON schema (title, unit, group, limits, conditional rows);
* one chart renderer on screen and in the PDF, for the optional `charts` of a result (axes and series of points).

The column (0.2.0) was the first test of this claim: it added a domain module, its detailing, a hand check and a registry entry. The one shared change it needed, charts, was made to the contract, so every later element can use it.

The slab and the footing (0.3.0) were the second test. Each was a domain module, its detailing, a hand check and a registry entry; the slab's tables went into a kernel module (`is456_slabs.py`) that the footing reuses for minimum steel. The shared changes were small and general: the workspace's two drawing tabs now show an element's first and second views and take their titles (a plan for slabs and footings, a section for members), and the drawing model gained vertical text.

The combined footing (0.6.0) was the third: a domain module, its detailing, a hand check and a registry entry, with three drawing views and two charts through the shared contract and no change outside the domain.

Adding a column, slab or footing is therefore: a domain module, a hand check, a registry entry. No endpoint, migration, exporter or screen. The same pattern is the template for the water, sewerage and highway engines.

The population forecast (WAT-001) was the test of that last sentence, and the registry became every discipline's (D93). An element declares its `discipline` (structural, water, sewerage) and whether it is a `member`. A calculation that is not a member takes no members and has no schedule, take-off or drawing: the registry leaves the group's fields out of its schema, and the workspace leaves those panels and exports out. Its engine lives in its discipline's domain (`app/modules/water/domain/`), and the registry imports it, the one import across domains the architecture test allows. The water screen is the structural screen's component filtered to water (`DisciplinePage`). Its designs are rows of `structural_designs`, reached through the same endpoints. The structural context is, in effect, the design context; renaming it would break the archive format and every migration for a word, so it keeps its name. The shared changes were to the chart contract, for every element: an axis of years not from nought, and a series' place in the palette, ink and dashes (`exports/chart_layout.py` lays them out for the PDF and Word).

The water demand (WAT-002) needed the forecast's figures without an endpoint (D94). A table input may declare `import_from` in its schema: the element type it is filled from, a list of that design's result data for each column, and the field that records the source. The property grid offers "Take from a ...", the workspace lists the project's designs of that type from the designs list, reads the one chosen with `GET /designs/{id}`, and zips its lists into the rows. The figures are copied into the inputs, not linked, so a saved design still reproduces itself from its own inputs, and the source records the design and revision they came from. The transmission main (WAT-010) declared the same for its demand, from the water demand's years and average daily demand, with no change to the client: the pattern holds for the next calculations of a scheme. It added one thing to the chart contract: an axis may give `ticks` of its own (the diameters offered, the points of a route), and then runs from the first to the last. The service reservoir (WAT-020) took three columns of the water demand the same way, and drew its step charts of the flows through the day with the same contract.

The EPANET import and export (WAT-040) gave the registry file formats (D96). An element may declare `imports` and `exports`, each a `FileImport` or `FileExport` with its key, title, extensions or suffix, and its reader or writer, a pure function in the element's domain (`water/domain/epanet.py` for the distribution network). Two endpoints serve every element's formats: `POST /structural/{type}/import/{format}` takes a file's text and returns a summary, notes and the inputs it holds, saving nothing, or 422 with each reason the file cannot be taken; `GET /designs/{id}/export/{format}` (and a revision's) writes a saved design. The workspace's ribbon offers an Import button for each import and an Issue button for each export; the inputs read go into the editor, checked and saved as a revision like any edit. The schema gained hints the property grid and the reports read: a `pattern` and an `invalid` message for a text cell, `row_label` for the column naming a row, and `report: false` for an input kept but not printed. A network of 3,000 junctions stays a design's inputs (D95), its tables paged on the screen and its reports' long tables built in one piece.

The pump selection (WAT-050) needed single figures of other designs, not lists: the main's bore, formula and C, a sump's or an intake's levels (D97). An `import_from` hint may name `fields` instead of `columns`, an input field for each figure of the design's result data, in the input's units, and sit on a text field. The property grid shows "Take from a ..." under that field, the same dialog chooses the design, each field named takes its figure (a number, a word, or nothing, a whole number rounded), and the text field records the design and revision, as a table's note does. A field may name more than one kind of design, `import_from` a list of hints, a button each. A design saved before it offered a figure is told to be opened and saved again. The figures a design offers are data only, so its engine's version does not change. The chart contract gained `label_sides`, a series' label for each point drawn to its left or right or not at all where points crowd, the table still naming every point; `exports/chart_layout.py` places them for the PDF and Word.

The rectangular water tank (STR-024) takes its plan, depth and levels from a service reservoir the same way, from figures the reservoir holds in its data (D97). But a reservoir may be circular or elevated, and the tank designs neither (D98). A hint may therefore name `only`, a figure of the design's data with the words it may hold, and `only_why`, the reason another kind is refused. The client checks the design chosen before any field changes and says why it cannot be taken. A design saved before it gave the figure is asked to be opened and saved again, as for any figure missing, rather than called another kind. The dialog still lists every design of the type, so a reservoir the tank cannot take is refused with its reason rather than missing from the list. The tank is a member like the footings, the first structure retaining a liquid. It needed no endpoint, table or screen: two kernels, a domain module and a registry entry.

The circular water tank (STR-073) needed even less: a kernel, a domain module and a registry entry, and no change to the client. Its hint takes only a circular reservoir resting on the ground (D98), and maps the reservoir's compartments to the design's members (D99), so one calculation serves every tank alike and the design groups multiply the schedule and the quantities. The two tanks share their sections (`structural/domain/tank_sections.py`: a face's bars, a floor's mesh and the bars at its edge, the earth at rest, the sheet's materials, and the points that can govern a face), so a fix to one is a fix to both. The clause index files a module shared that way under every element that uses it.

The sewer network (SEW-001) opened the third discipline, sewerage, with nothing new in the pattern: an engine in `app/modules/sewerage/domain/`, two kernels, a registry entry with `discipline="sewerage"`, and the screen `DisciplinePage` filtered to it. It holds its manholes and reaches as tables of its inputs, up to 600 and 500, designed in the request in about 0.1 s, so the job queue waits still (D95). It takes the supply per head, the years and the first year's share of the population from a saved water demand as fields of the form (D97): the demand's data gained the three figures, so a calculation of one discipline is filled from another's with no change to the client's "Take from". Its own data gives the main outfall's invert, population and flows, for the pumping station and the treatment plant that follow.

The manhole schedule (SEW-002) needed one thing new: quantities that are neither concrete, formwork nor steel (D104). A design's `quantities` may carry `lines`, each a key, a description, a unit (m3, m2, kg, m, or `no` for a number) and a value, with the `basis` of measurement as before. The estimation context reads them beside a member's fixed quantities (`design_lines`, `design_quantity` in its domain): the project's quantities list them, an item links to one by its key, the link records the line's description and unit, the units convert as for a member's (a length to m, rm or Rmt, a number to Nos or each), and a revision that changes or drops the line marks the item. The comparison of revisions, the PDF and Word reports, the workspace's quantities panel and the estimate's exports read the lines too, so no element needs an endpoint or a table of its own for quantities. The registry's `takeoff` says a calculation reports such lines, and its workspace gets the quantities panel a member always has. The schedule takes its network as laid from the sewer network, whose data gained the manholes and reaches as rows a table takes as they are (D97), and refuses a network the sewer network would not take, with the same reasons, through the tree check they share.

The sewage pumping station (SEW-020) needed nothing new: an engine in `app/modules/sewerage/domain/`, a registry entry, and the kernels the water elements already had, the pump's curve and operating flow (`app/engineering/pumping.py`) and the wave speed, atmosphere and vapour head (`app/engineering/hydraulics.py`), shared across the disciplines as pure functions. It takes its inflow, years and invert from a saved sewer network as fields of the form (D97): the network's data gained its main outfall's averages and peaks with the infiltration, rounded as the form shows them.

The sewage treatment plant (SEW-010) needed nothing new either. One element designs the whole plant, as the water treatment plant is one (D100): its units share the flow, each sized by a function of its own that returns a frozen dataclass, so the hand check can plant a fault in one unit and see it caught. Two kernels are new, both pure: `activated_sludge.py` for the cells' kinetics, the oxygen, its transfer and the blowers, and `discharge.py` for the notified standards, a code that is not a BIS standard entered in the register as a notification (kind "other") whose designation the citation parser reads. The water treatment plant's `unit_processes.py` gained the grit's settling, the screens' head loss and the proportional weir, shared across the disciplines. The plant takes its inflow, years, populations and site's level from a saved sewer network (D97).

Design groups (STR-028) went the other way: a feature for every element, made once in the registry. `ElementSpec` adds two fields to every element's schema (the number of members and their marks, after its `mark`), takes them off before the engine runs and applies them to its result (`domain/groups.py`): the schedule and quantities for all the members. The fields carry `quiet_default`, so a value left out reads as the default and a report prints them only away from it; a design saved before them is one member. The result is stored with the totals, so the estimate, the comparison and the exports needed no change of their own beyond showing the members.

## 4. The engineering kernel

`app/engineering/` is the part that must be right. It has these pieces.

**Calculation sheet** (`trace.py`). Engines do not return numbers; they return a sheet: sections of *steps* (reference, description, symbolic equation, substituted numbers, value, unit) and *checks* (demand, operator, capacity, verdict, utilisation), plus *flags* for the designer. The screen, the PDF and the tests all read this one structure, so they cannot disagree.

**Code rules** (`is456.py` and `is456_slabs.py`; `is3370.py` for structures retaining a liquid, STR-024 and STR-073; later `irc37.py`, `cpheeo.py` and so on). One function per clause, named for what it computes, with the clause in its docstring. Tables are transcribed once and cross-checked by tests against a second source where one exists (Table 19 against the SP 16 closed form; the steel curve against SP 16 Table F; Table 27 generated from its Rankine-Grashoff expressions and compared with the printed values).

**Drawing model** (`drawing.py`). A drawing is a list of primitives in millimetres. The canvas renders it as SVG, the exporter writes it as DXF with real DIMENSION entities, the report embeds it. One description, three outputs.

**Reinforcement data** (`rebar.py`). Bar sizes, areas, unit masses.

**Continuous beam analysis** (`continuous.py`). The three-moment equation for a beam on knife-edge supports, the arrangements of imposed load of Cl. 22.4.1, points of inflection and the moment envelope. The continuous beam uses it to place the ends of its top bars; its design moments stay those of Table 12.

**Section analysis** (`rc_section.py`). A section under axial load and bending by strain compatibility (Cl. 39.1), its outline a `Shape`: a rectangle, the Fig. 21 block integrated in closed form for any neutral-axis depth, or a circle, the plateau in closed form and the parabola by Gauss-Legendre quadrature. Bars on the Fig. 23 curves, the capacity at an axial load, the balanced state and the interaction curve. In flexure alone, `Tiered` is a section that widens downward from its top (a sloped or stepped footing's section, Cl. 34.1.1), its block integrated exactly by Gauss-Legendre between its corners; `flexure_tension_steel` finds the neutral axis and steel for a moment, `flexure_limiting_moment` the moment at x_u,max. Used by the rectangular and circular columns and the isolated footing; walls and pile caps will use it. The isolated footing's shape is `structural/domain/footing_outline.py`: the height of the top at a point, the section across at a distance, the least height round a perimeter, the volume, the formwork and the frustum of Cl. 34.4.

**Plates** (`plates.py`). Thin plates in bending by Kirchhoff's theory: the walls of a tank, rectangles standing on a base and joined along vertical lines, each under a pressure varying with height. The elements are the conforming rectangles of Bogner, Fox and Schmit, graded from the joints. The walls meeting at a joint hold it in their planes and share its rotation, so the moments at the corners come from the analysis. The base is fixed or hinged, the top free, hinged or fixed. The matrix is factorised once by Cholesky within its envelope, the unknowns in the reverse Cuthill-McKee order, and every case is solved from it. Moments at a fixed edge or a joint are taken by equilibrium, which converges faster there than the curvatures do; the forces on the edges come from the reactions. Tests compare it with Navier's and Timoshenko's plates, and the tank's hand check with finite differences.

**Shells** (`shells.py`). Shells of revolution for tanks. A cylindrical wall bends under an axisymmetric pressure, by the thin shell's equation D w'''' + (E t / R^2) w = p, solved exactly: the height cut where the pressure steps or bends, each part the rings' share of the pressure plus four waves decaying from its ends, the constants from the ends' conditions and continuity between the parts. The foot is fixed, hinged or free to slide, the top free or held. It gives the ring tension, the vertical moment and the shear up the wall and the reactions of the foot and the top. A spherical dome's membrane forces under its weight and an imposed load, its thrust and its classical buckling pressure complete it. Tests compare it with Timoshenko's long tanks, a short wall as a beam and the wall's equilibrium, and the circular tank's hand check integrates the equation step by step.

Rules for every engine:

1. Pure function of its inputs. No database, no clock, no randomness. The same inputs give the same sheet on every machine, which is what makes a stored design reproducible and an approval meaningful.
2. A failed limit is a result, not an exception. The engine reports `not_ok` with the check that failed. It stops only when it cannot go on (deep beam, no bar arrangement fits), and then says what to change.
3. Every engine carries a version. A stored design records the engine version that produced it.
4. Every engine has an independent hand check (`tests/handcheck/check_*.py`) written from the code text by a different route, run in CI.
5. Code interpretations are recorded in [CODE_REGISTER.md](CODE_REGISTER.md), not buried in code.

## 5. Runtime topology

```mermaid
flowchart TB
    subgraph Server deployment
        LB[TLS reverse proxy] --> APP1[app container<br/>API + web client]
        LB --> APP2[app container]
        APP1 & APP2 --> PG[(PostgreSQL 16 + PostGIS)]
        APP1 & APP2 --> RD[(Redis)]
        WK[Celery workers] --> RD
        WK --> PG
        APP1 & APP2 & WK --> OS[(Object storage)]
    end
    subgraph Desktop install
        EL[Electron shell] --> LOC[same app, one process<br/>SQLite file, local folder]
    end
    subgraph Browser
        PWA[PWA: app shell cached offline]
    end
```

* **Web**: stateless application containers behind a proxy; PostgreSQL holds all state. Built and verified (without the proxy, Redis and workers, which nothing uses yet).
* **Single-process mode**: with `CLP_STATIC_DIR` set, the API process also serves the built client. `python -m app.serve` brings the database to the latest schema and then serves; it is the small-server deployment and exactly what the desktop shell starts. Built and verified end to end in a browser.
* **Desktop**: an Electron shell (`desktop/`) starts the server bundled by PyInstaller against a SQLite file in the user's data folder, on `127.0.0.1` at a port kept from start to start, and shows the client in its window. The server watches the shell and stops if it dies. Linux AppImage and Windows NSIS installers are built and smoke-tested in CI (`civillabpro-desktop.yml`); see `desktop/README.md`.
* **Observability**: every request has an id (`X-Request-ID`) and a line in the log (JSON in production, text on the desktop); an unexpected error is logged with its traceback and the user is given the id as a reference; Prometheus metrics at `/api/v1/metrics` behind a token; screens report their own failures to the log. See `docs/OPERATIONS.md` and module note 21.
* **PWA**: manifest and service worker are generated at build. The shell loads offline; API calls need the server. Offline editing with sync is a later decision (see section 11).

### 5.1 Long-running work (designed)

Interactive calculations (a member design takes 10 to 100 ms) run in the request. So does a distribution network of the size a design holds, up to 20 reservoirs, 3,000 junctions and 4,000 pipes, typed in or read from an EPANET file (D95, D96): the gradient method solves the largest in about 2 s, and its reports take 2 to 7 s; a network whose equations would take more than 8 million multiplications to factorise (many long loops) is refused, to be designed by zones. So does an extended period simulation (D101): a day of the largest network at hourly steps takes about 7 s, and a simulation whose steps would take more than 60 million operations in all is refused, to be shortened, run at longer steps or divided into zones. Work that takes longer goes to Celery through Redis: longer simulations, batch reports, AI calls. The API returns a job ID; progress and completion reach the client over a WebSocket channel per user. The queue is introduced with the first work that takes seconds, not before (D11), and with it how the desktop app, one process without Redis, runs that work.

## 6. Data architecture

Full schema: [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md).

* **One schema, two engines.** Every model uses portable types (UUID keys, UTC timestamps, JSON documents that become JSONB on PostgreSQL). The same Alembic history runs on PostgreSQL and SQLite; a test compares the migrated schema with the models on both.
* **Multi-tenancy by organisation.** Every business row carries `org_id`. Every query in a service filters by the caller's organisation, and another tenant's record reads as *not found*, never *forbidden*. Tests attack this boundary on every endpoint. Inside an organisation, a restricted project is read the same way by those who are not its members (D48).
* **Documents beside columns.** A design's inputs and full result are JSON documents; the columns beside them (status, utilisation, revision, review state) are what lists and dashboards query. New element types need no migration.
* **Revisions, not overwrites.** Saving new inputs archives the previous state. An issued calculation can always be reproduced.
* **Audit trail.** An append-only log of who did what, written in the same transaction as the change.
* **Backup and transfer.** A project travels between installations as one JSON archive (format `civillabpro.project`, version 4) with its designs, revisions and review record, estimates and files, imported as calculated. A single-organisation SQLite database is backed up from the client by `VACUUM INTO`; PostgreSQL by `pg_dump`. Procedures: [OPERATIONS.md](OPERATIONS.md).
* **Spatial data** (designed): PostGIS geometry columns on PostgreSQL; on SQLite the same features are stored as GeoJSON with bounding-box columns, which is enough for the desktop viewer.
* **Files** (PLAT-012): a project's files are kept behind one port, `app/core/storage.py`, with two adapters: a folder (the desktop's `civillabpro-files` beside its database; a volume on servers) and any S3-compatible object store, path-style, signed with AWS Signature Version 4 by the standard library (checked against botocore's signatures in the tests). The database's `files` table stores each file's key (`<organisation id>/<file id>`), size and SHA-256 digest, never its bytes; a read is checked against the digest. The store follows the transaction: contents written by a request that fails are removed (`after_rollback`), contents of a deleted file or project are removed only once the deletion is committed (`before_flush` notes them, `after_commit` removes them). A backup stays one `.db` file, with the contents inside it, written back to the store when the server starts on it; the project archive carries them in base64 (format 4) (D57).

## 7. Security

| Concern | Decision |
|---|---|
| Passwords | Argon2id; rehash on login when parameters change |
| Sessions | 30-minute JWT access token (memory only in the client) and a rotating opaque refresh token stored as a SHA-256 digest. The client holds the refresh token as an httpOnly, SameSite=Strict cookie scoped to `/api/v1/auth` (Secure over HTTPS), read only with the `X-CLP-Session: cookie` header; other API clients may keep it in the body (D49) |
| Token theft | A reused refresh token ends every session of that user |
| Second factor | Optional per person (IDN-015): a time-based code from an authenticator app (RFC 6238) after the password, or a single-use recovery code; the password step answers 202 with a five-minute challenge, never the tokens; wrong codes count towards the account lockout and the address limit; a reset link asks for the code too |
| Invitations and resets | One-time links kept as SHA-256 digests, the token in the URL fragment (never sent to a server, so out of logs and the Referer). An invitation lasts 7 days and makes the account without a password; a reset lasts 60 minutes. A newer link ends the older, setting the password ends them all and every session. An anonymous reset request answers the same whether or not the account exists and mails after the answer; it is off without a mail server. Where there is no mail server or the mail fails, the administrator is shown the link to hand over. Only an owner may send an owner a link (D50) |
| Brute force | Five failed logins lock the account for 15 minutes. Each client address is also limited in a 15-minute window: 20 failed sign-ins or link uses, 5 reset requests, 10 registrations; then 429 with `Retry-After` until the window ends. Successful sign-ins and refreshes are not counted. The counts are kept per process, in memory; behind a proxy the address is the forwarded one, as far as `FORWARDED_ALLOW_IPS` trusts it; the desktop, answering only 127.0.0.1, turns the limits off (D54) |
| Single sign-on | An organisation's OpenID Connect provider (IDN-013): the authorization code flow with PKCE, the state, nonce and verifier in a signed ten-minute cookie; the ID token's RS256 signature verified against the provider's keys with the standard library, and its issuer, audience, expiry and nonce checked; trusted only for the organisation's own email domains; the person known by the provider's subject after the first sign-in; a one-time ticket of two minutes in the URL fragment hands the sign-in to the client, and the second factor is still asked (D92) |
| Authorisation | Endpoints require a permission (`design:approve`), roles map to permission sets; five system roles and the organisation's own (IDN-011), never beyond the giver's permissions |
| Four-eyes rule | A design is approved by someone other than its designer, and only when every check is OK; revising it withdraws the approval |
| Tenancy | Organisation filter in every service; cross-tenant access returns 404 |
| Project access | A project may be restricted to its members; owners and administrators (`project:access`) open every project and change who opens it. To anyone else a restricted project and everything in it answers 404 and is left out of every list, count, search and audit entry, exactly as another tenant's is: services take the viewer, not the organisation, and one module (`projects/access.py`) decides. A test walks every project-scoped route as non-members (D48) |
| Input | Pydantic validation at the edge and again in the domain; unknown fields are rejected |
| Errors | One envelope `{"error": {"code", "message", "details"}}`; no stack traces leave the server; an unexpected error answers only with a reference (the request id) that finds its traceback in the log |
| Logs | Ids only: no bodies, query strings, tokens, passwords, client addresses, names or emails; uvicorn's access log is off. A failed mail is logged with the server's error and without the address |
| Metrics | Off unless `CLP_METRICS_TOKEN` is set; then only for that bearer token, compared in constant time |
| Production guard | The server refuses to start in production with the development secret or (unless explicitly allowed) SQLite |
| Static files | Path traversal out of the client folder is blocked and tested |
| Project files | Read with the project's access, written with `file:write` (engineers, administrators, owners). Stored under a key the application makes, never the name given; the name is cleaned (no path, control characters or direction overrides). Always served as an attachment with `X-Content-Type-Options: nosniff` and the media type of its extension, never what the client sent, so an uploaded page cannot run in the application's origin. Size limited (`CLP_FILE_MAX_MB`) while the body is read; contents checked against their SHA-256 digest on every read, in an archive and in a backup |

Custom roles (IDN-011, note 47): an organisation's own named sets of the same permissions, resolved for each request from the user's stored role; no one gives, defines or changes a role with a permission they do not hold. Single sign-on (IDN-013, note 48): an organisation's OpenID Connect provider signs in the people at its email domains, in place of the password and before any second factor. Open items, tracked in the backlog: digital signatures on issued reports.

## 8. Client architecture

React 19, TypeScript (strict), Vite, Tailwind for layout, MUI for controls, TanStack Query for server state, Zustand for interface state, React Hook Form for forms.

```
src/
  api/         client (token refresh, error envelope, downloads), types, query hooks
  app/         theme, module registry
  stores/      auth, ui (tabs, ribbon, palette, calculator)
  shell/       ribbon, sidebar, document tabs, status bar, command palette, floating calculator
  components/  property grid, drawing canvas, calculation sheet, schedule, status
  pages/       sign-in, dashboard, projects, structural, design workspace, users
  lib/         calculator parser, formatting
```

* **Shell**: a ribbon with a Home tab and a contextual tab the current page registers; a module sidebar that also shows the roadmap; open documents as tabs; a status bar with server state; Ctrl K for commands and search; a draggable calculator; light and dark themes.
* **Design workspace**: dockable panels (dockview). Inputs change, are validated against the schema limits, debounced, and sent to the calculate endpoint; the previous result stays on screen until the new one arrives. Reports are issued only from a saved revision.
* **Schema-driven forms**: the property grid is generated from the element's JSON schema. The client holds no per-element form code. A list of records (the spans of a continuous beam, its point loads) is a table field: the server inlines the rows' schema (`ElementSpec.input_schema()`), the grid edits it as a table and the report prints a line per row.
* **Code splitting**: the dashboard (charts), the workspace (docking) and administration load on demand.
* **No external requests**: fonts and icons are bundled, so the desktop install works offline.

## 9. AI assistant (designed)

The assistant will explain codes, review calculations and draft documents. Three constraints shape it:

1. **It never produces a design number.** Numbers come from the kernel. The assistant is given the kernel's engines as tools and returns their calculation sheets; its own text explains and cites.
2. **It answers from the standards library, with citations.** Retrieval over the clause index (PostgreSQL full-text search plus vector search with pgvector), and every statement about a code carries the clause it came from. No citation, no claim.
3. **The provider sits behind a port.** An LLM gateway interface with one adapter per provider; the default adapter targets the Claude API with the model set in configuration. Prompts, tool definitions and evaluation sets are versioned in the repository. Calls go through the job queue and are logged to the audit trail.

Copyright: most Indian Standards are copyrighted by BIS. The library stores clause references, the organisation's own notes and licensed text the organisation uploads; it does not ship code text.

## 10. Quality

| Level | What | Where |
|---|---|---|
| Rule | each clause function against printed values | `tests/unit/test_is456.py` |
| Engine | worked example, every branch, stop states, a sweep of several hundred inputs | `tests/unit/test_beam.py` |
| Hand check | independent recomputation by a different method | `tests/handcheck/` |
| Architecture | layering rules | `tests/unit/test_architecture.py` |
| API | auth, roles, tenancy, revisions, approval, exports | `tests/api/` on SQLite and PostgreSQL |
| Schema | migrations equal models | `tests/api/test_migrations.py` |
| Client | calculator, markup, property grid, sheet, drawing, state that follows a prop | `src/**/*.test.ts(x)` |
| Lint | the React hooks rules and the compiler's checks, no warnings | `npm run lint` (`frontend/lint/`) |
| End to end | a browser walkthrough of the whole flow | `e2e/walkthrough.js` |

CI (`.github/workflows/civillabpro-ci.yml`) runs every level on every push, the walkthrough in Chromium against the built client served by the API.

## 11. Decisions still open

| Question | Options | Decide by |
|---|---|---|
| Offline editing on desktop: local-only projects, or sync with a server | local file with export/import; or change log and merge | phase 2 |
| Frame analysis | own stiffness solver; or import forces from STAAD / ETABS files | before the column engine |
| DWG | DXF only; or ODA converter under licence | GIS phase |
| EPANET | call the open-source EPANET toolkit; or own solver | **decided** (D95, D96, D101): own solver (the gradient method, `engineering/network.py`; for an extended period, EPANET's method for pumps, valves, tanks and controls in `engineering/extended_period.py`), EPANET's file read and written (`water/domain/epanet.py`), tested against EPANET 2.2's answers and, for the extended period, EPANET 2.3's, the toolkit built from its source only to write the test fixtures; no binary shipped |
| Report signing | organisation certificate (DSC); or hash and QR verification only | LIMS phase |

## 12. Folder structure

```
civillabpro/
  README.md
  Dockerfile                     one image: API + built client
  deploy/                        docker-compose.yml, .env.example
  docs/                          this file, schema, roadmap, backlog, code register, project memory, module notes
  e2e/walkthrough.js             browser walkthrough
  backend/
    pyproject.toml  alembic.ini  alembic/versions/
    app/
      main.py                    assembles routers; optional client serving
      core/                      config, database, security, errors, dependencies, logs, telemetry (request ids, access log), metrics
      engineering/               trace, is456, is456_slabs, continuous, rebar, drawing, rc_section, cpheeo, cpheeo_sewerage, sewers and the other kernels   (pure)
      assets/fonts/              report fonts
      modules/
        identity/                models, schemas, permissions, service, router, logo (the letterhead's logo, checked and normalised)
        projects/                models, schemas, service, router, access (who opens a project: the one place that decides)
        structural/
          domain/                beam, continuous_beam, column, circular_column, slab, slab_panels, footings, pile_cap, combined_pile_cap, retaining_wall, staircase, dog_legged_stair, open_well_stair, stair_across and their detailing, registry   (pure)
          exports/               pdf_report, docx_report, raster (its pictures), chart_layout, bbs_xlsx, dxf, letterhead (shared with estimation)
          models, schemas, service, router
        water/
          domain/                population (the forecast) and the other water engines, entered in the structural registry   (pure)
        sewerage/
          domain/                network (the sewer network), entered in the structural registry   (pure)
        dashboard/               router (read models, search)
        system/                  router (health, metrics, client error reports)
        transfer/                schemas, service, router (project archive, database backup)
        models_registry.py
    tests/  unit/  api/  handcheck/
  frontend/
    package.json  vite.config.ts  index.html
    src/  api/  app/  stores/  shell/  components/  pages/  lib/
```

A new module adds `backend/app/modules/<name>/` (with its own `domain/`), one include in `main.py`, one import in `models_registry.py`, one migration, one entry in `frontend/src/app/modules.ts` and its pages.
