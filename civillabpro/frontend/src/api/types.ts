// Mirrors the backend response models (app/modules/*/schemas.py).

/** `refresh_token` is null for this client: it asks for the token as an httpOnly cookie (IDN-012). */
export interface TokenPair { access_token: string; refresh_token: string | null; token_type: "bearer"; expires_in: number }
/** The password was right and the account asks for a code too (IDN-015): sent back with the code to /auth/login/two-factor. */
export interface TwoFactorChallenge { two_factor_required: true; challenge: string; expires_in: number }
/** The password was right; the organisation requires two factors and the account has none (IDN-018): set them up first, with
 *  /auth/login/two-factor/setup and /auth/login/two-factor/enable. */
export interface TwoFactorSetUpChallenge { two_factor_setup_required: true; challenge: string; expires_in: number }
/** Two factors set up at sign-in: the tokens, and the recovery codes, shown once. */
export interface SetUpSignIn extends TokenPair { codes: string[] }
/** A new key for an authenticator app: in base32 to type in, as the otpauth address, and as a QR code (SVG). */
export interface TwoFactorSetup { secret: string; uri: string; qr_svg: string }
export interface RecoveryCodes { codes: string[] }
/** A system role's code; a user's `role` is one of these or the id of one of the organisation's own roles (IDN-011). */
export type SystemRole = "owner" | "admin" | "engineer" | "reviewer" | "viewer";
/** `invited`: invited and not yet joined, so no password is set until the invitation's link is used (IDN-014). `two_factor`: signing
 * in asks for a code from an authenticator app as well (IDN-015). `single_sign_on`: has signed in through the organisation's provider (IDN-013). */
export interface User {
  id: string; email: string; full_name: string; designation: string; role: string; role_label: string; is_active: boolean; invited: boolean;
  two_factor?: boolean; single_sign_on?: boolean;
  last_login_at: string | null; created_at: string;
}
export type OrgKind = "consultant" | "contractor" | "government" | "laboratory" | "academic";
/** The organisation and its letterhead (PLAT-017). `logo_digest` is set when there is a logo, and changes with it. `require_two_factor`:
 *  everyone signs in with two factors, a member without them setting them up at the next sign-in (IDN-018). */
export interface Organization {
  id: string; name: string; kind: OrgKind; address: string; contact: string; logo_digest: string | null; require_two_factor?: boolean;
  created_at: string; updated_at: string;
}
export interface Me extends User { organization: Organization; permissions: string[]; recovery_codes_left?: number; two_factor_since?: string | null }
/** A role a user may be given (IDN-011): `role` is the key a user is given (a system code, or the custom role's `id`). `assignable`: the
 * reader may give it (they manage users and hold every permission it has); `editable`: a custom role the reader may change or delete. */
export interface RoleInfo {
  role: string; id: string | null; label: string; description: string; permissions: string[]; system: boolean; holders: number;
  assignable: boolean; editable: boolean;
}
export interface RoleInput { name: string; description: string; permissions: string[] }
/** One permission of the catalogue, with what it needs (`implies`); `org:manage` is the owner's alone (`grantable` false). */
export interface PermissionInfo { code: string; label: string; group: string; description: string; implies: string[]; grantable: boolean }
/** What the sign-in page may offer (IDN-014); `single_sign_on`: some organisation here signs in through its provider (IDN-013). */
export interface AuthOptions { self_registration: boolean; password_reset_by_mail: boolean; single_sign_on?: boolean }
/** The organisation's OpenID Connect provider (IDN-013), as its owner sees it: never the client secret, only whether one is saved.
 * `redirect_uri`: the address to register at the provider. `default_role`: what the accounts it makes are given. */
export interface SsoSettings {
  redirect_uri: string; enabled: boolean; provider_name: string; issuer: string; client_id: string; client_secret_set: boolean;
  domains: string[]; create_accounts: boolean; default_role: string; updated_at: string | null;
}
/** `client_secret` left out keeps the one saved; an empty one clears it (a public client, PKCE alone). */
export interface SsoInput {
  enabled: boolean; provider_name: string; issuer: string; client_id: string; client_secret?: string; domains: string[];
  create_accounts: boolean; default_role: string;
}
/** What a test of the provider found. */
export interface SsoTest { issuer: string; authorization_endpoint: string; token_endpoint: string; jwks_uri: string; signing_keys: number; pkce: boolean }
/** How an invitation or password link reached its user: mailed (`sent`), or `link` to hand over, with the `reason` it was not mailed. */
export interface LinkOut { sent: boolean; link: string | null; expires_at: string; reason: string | null }
export interface InvitationOut extends LinkOut { user: User }
/** What a link is for, read before it is used. */
export interface LinkInfo { purpose: "invitation" | "reset"; email: string; full_name: string; organization: string; expires_at: string }

export interface Project {
  id: string; code: string; name: string; client: string; location: string; state: string; project_type: string;
  status: "planning" | "active" | "on_hold" | "completed"; description: string; start_date: string | null; end_date: string | null;
  created_at: string; updated_at: string; design_count: number;
  /** Opened only by its members and by those whose role chooses members (IDN-010). */
  restricted: boolean;
}
export interface ProjectPage { items: Project[]; total: number }
export interface ProjectMember { user_id: string; full_name: string; designation: string; role: string; role_label: string; is_active: boolean }
/** Who opens a project: while it is restricted, its members; always, those whose role chooses members (`managers`, `project:access`). `can_manage`: the reader may change it. */
export interface ProjectAccess { restricted: boolean; members: ProjectMember[]; managers: ProjectMember[]; can_manage: boolean }
export interface ProjectAccessChange { restricted: boolean; members: string[] }

export interface Step { kind: "step"; ref: string; title: string; eq: string; sub: string; value: number | string | null; unit: string; dp: number }
export interface Check {
  kind: "check"; id: string; ref: string; title: string; lhs_label: string; lhs: number; op: "<=" | ">="; rhs_label: string; rhs: number;
  unit: string; ok: boolean; util: number | null; dp: number;
}
export interface Flag { level: "info" | "warning" | "error"; message: string; ref: string }
/** The results for many like things, a row each (the nodes or pipes of a network): a cell is a number, a word, or null (a dash). */
export interface TableItem {
  kind: "table"; ref: string; title: string; columns: { title: string; unit: string; dp: number }[]; rows: (number | string | null)[][];
}
export interface Sheet { sections: { title: string; items: (Step | Check | TableItem)[] }[]; flags: Flag[] }

export interface BbsItem {
  mark: string; description: string; shape: string; dia: number; count: number; dims: Record<string, number>; cutting_length_mm: number;
  total_length_m: number; unit_weight_kg_m: number; weight_kg: number; formula: string;
  /** For a design of several members (STR-028): the bar's number in all of them; `count` is one member's, lengths and mass all of them. */
  total_count?: number;
}
export interface Bbs {
  member: string; members: number; items: BbsItem[]; summary: { dia: number; length_m: number; weight_kg: number }[]; total_weight_kg: number; stirrup_count: number; notes: string[];
  /** The marks of the members a design is for, where given, and one member's mass (STR-028). */
  member_marks?: string[]; member_weight_kg?: number;
}
/** A line of a design's own quantities (D104): a sewer network's pipes of one bore, its excavation in one stage of depth. A count is
 * in "no", shown as Nos. */
export interface QuantityLine { key: string; label: string; unit: "m3" | "m2" | "kg" | "m" | "no"; value: number }
export interface Quantities {
  /** A member's; a calculation that is not a member (a sewer network's manholes) reports only its own lines. */
  length_m?: number; concrete_m3?: number; formwork_m2?: number; steel_kg?: number; steel_kg_per_m3?: number | null;
  /** A footing's levelling course, and its excavation and backfill when the founding depth is given. */
  pcc_m3?: number; excavation_m3?: number; backfill_m3?: number;
  lines?: QuantityLine[];
  basis: string[];
  /** A design for several members (STR-028): the quantities are for all of them, one member's in `per_member`. */
  members?: number; per_member?: Partial<Record<"concrete_m3" | "formwork_m2" | "steel_kg" | "pcc_m3" | "excavation_m3" | "backfill_m3", number>>;
}

export type Layer = "concrete" | "rebar" | "stirrup" | "dimension" | "text" | "support" | "centerline";
export type Primitive =
  | { t: "line"; x1: number; y1: number; x2: number; y2: number; layer: Layer }
  | { t: "polyline"; points: [number, number][]; closed: boolean; layer: Layer }
  | { t: "circle"; cx: number; cy: number; r: number; layer: Layer; filled: boolean }
  | { t: "text"; x: number; y: number; text: string; h: number; anchor: "start" | "middle" | "end"; layer: Layer; rot?: number }
  | { t: "dim"; x1: number; y1: number; x2: number; y2: number; offset: number; horizontal: boolean; text: string; h: number; layer: Layer }
  | { t: "leader"; x: number; y: number; tx: number; ty: number; text: string; h: number; layer: Layer };
export interface DrawingView { id: string; title: string; scale_note: string; items: Primitive[]; bounds: [number, number, number, number] }
export interface Drawing { title: string; views: DrawingView[]; notes: string[] }

/**
 * A series of a chart. `slot` is its fixed categorical colour (1 to 5), kept when another series is left out; `ink` draws it in a neutral
 * ink instead (the data, the figure adopted); `dashed` dashes a line; `labels_left` sets its points' labels to their left; `label_sides`,
 * one for each point, draws its label to its left or right, or not at all where labels of points close together would run into each
 * other (the table and the tooltip still name it).
 */
export interface ChartSeries {
  name: string; kind: "line" | "point"; points: [number, number][]; labels?: string[];
  slot?: number; ink?: "muted" | "strong"; dashed?: boolean; labels_left?: boolean; label_sides?: LabelSide[];
}
export type LabelSide = "left" | "right" | "none";
/** An axis starts at nothing unless `from_zero` is false; `year` shows its values as years. */
export interface ChartAxis { label: string; unit: string; from_zero?: boolean; year?: boolean; /** Ticks of its own (the diameters offered): the axis runs from the first to the last. */ ticks?: number[] }
export interface Chart { id: string; title: string; x: ChartAxis; y: ChartAxis; series: ChartSeries[]; note?: string }

export interface KeyResult { label: string; sym: string; value: number | string | null; unit: string; dp: number }
export interface DesignResult {
  element_type: string; engine_version: string; code_basis: string[]; status: "ok" | "not_ok" | "stopped"; stop_message: string | null;
  checks_passed: number; checks_total: number; max_utilisation: number | null; key_results: KeyResult[]; data: Record<string, unknown>;
  reinforcement: Record<string, unknown> | null; sheet: Sheet; bbs: Bbs | null; quantities: Quantities | null; drawing: Drawing | null;
  charts?: Chart[] | null;
}

export interface SchemaProp {
  title?: string; description?: string; type?: string; enum?: (string | number)[]; default?: unknown; minimum?: number; maximum?: number;
  exclusiveMinimum?: number; minLength?: number; maxLength?: number; anyOf?: SchemaProp[]; group?: string; unit?: string;
  show_if?: Record<string, unknown>; labels?: Record<string, string>;
  /** A year: shown without a thousands separator. */
  year?: boolean;
  /** What an empty optional field means, shown as its placeholder ("auto" when absent). */
  blank?: string;
  /** A field every element shares (the members a design is for): missing reads as its default, and a report prints it only away from it. */
  quiet_default?: boolean;
  /** A list of records (a table): its rows' schema, with the definitions inlined by the server. */
  items?: { properties?: Record<string, SchemaProp>; description?: string }; minItems?: number; maxItems?: number;
  /** Where a field can be filled from another design saved in the project: a table's rows (D94), or the figures a text field names
   * (D97); a list where there is more than one kind of design to take from. */
  import_from?: ImportFrom | ImportFrom[];
  /** Text to match (an ID), and what to say of text that does not. */
  pattern?: string; invalid?: string;
  /** A table's column that names its row: blank, the row's number. */
  row_label?: boolean;
  /** False for a field kept for another use (a network's map, for its EPANET file), which the report does not print. */
  report?: boolean;
}
/** A file an element reads its inputs from, or writes a saved revision as (D96). */
export interface FileFormat { format: string; title: string; extensions: string[]; suffix: string }
/** A file read: the inputs to merge into the design's, lines saying what was read, and what was left out or taken otherwise. */
export interface FileRead { values: Record<string, unknown>; summary: string[]; notes: string[] }
/** Where figures can be taken from: designs of this type, and either a table's columns, each from the list of that name in their data,
 * with the field that records which design they came from (D94); or fields of the form, each from the figure of that name, the text
 * field the hint is on recording the design (D97). ``only``: the words a design's data must give for it to be taken (a rectangular
 * reservoir on the ground), and ``only_why`` the reason, said of one that does not. */
export interface ImportFrom {
  element_type: string; title: string; columns?: Record<string, string>; fields?: Record<string, string>; note?: string;
  only?: Record<string, string[]>; only_why?: string;
}
export interface ElementSpec {
  type: string; title: string; description: string; engine_version: string; code_basis: string[]; limitations: string[];
  defaults: Record<string, unknown>; input_schema: { properties: Record<string, SchemaProp> };
  /** The discipline whose page lists it (D93). */
  discipline: "structural" | "water" | "sewerage";
  /** A structural member: the number of members and their marks, a bar schedule, quantities and a drawing. A calculation (a population
   * forecast) has none of these. */
  member: boolean;
  /** A calculation that reports quantities for an estimate, its own lines (a sewer network's manholes and quantities, D104). */
  takeoff?: boolean;
  /** The files its inputs can be read from, and a saved revision written as (an EPANET network, D96). */
  imports?: FileFormat[]; exports?: FileFormat[];
}

export interface DesignSummary {
  id: string; project_id: string; element_type: string; name: string; status: "ok" | "not_ok" | "stopped"; review_status: "draft" | "approved";
  revision: number; engine_version: string; max_utilisation: number | null; designed_by_name: string; approved_by_name: string;
  approved_at: string | null; created_at: string; updated_at: string;
}
export interface Design extends DesignSummary { inputs: Record<string, unknown>; result: DesignResult }

/** One revision in a design's history (UI-011): the current one, or a superseded one as archived. */
export interface DesignRevisionSummary {
  revision: number; current: boolean; status: "ok" | "not_ok" | "stopped"; review_status: "draft" | "approved"; engine_version: string;
  saved_by_name: string; saved_at: string | null; approved_by_name: string; approved_at: string | null; superseded_at: string | null;
  max_utilisation: number | null; checks_passed: number | null; checks_total: number | null;
}
export interface DesignHistory { design_id: string; element_type: string; name: string; revisions: DesignRevisionSummary[] }
/** The result as the engine named worked it then: not re-run, so older results may lack fields added since. */
export interface DesignRevision extends DesignRevisionSummary { inputs: Record<string, unknown>; result: Partial<DesignResult> }

/** Two revisions side by side, each as its engine worked it then (STR-027). */
export interface InputChange { key: string; group: string; title: string; unit: string; a: string[]; b: string[] }
export interface ComparedResult { label: string; unit: string; a: string; b: string; changed: boolean }
export interface CheckSide { ok: boolean; util: number | null; lhs: number; rhs: number; shown: string }
export interface ComparedCheck {
  id: string; ref: string; title: string; unit: string; state: "changed" | "added" | "removed" | "same"; a: CheckSide | null; b: CheckSide | null;
}
export interface ComparedAmount { label: string; unit: string; a: number | null; b: number | null; change: number | null; dp: number }
export interface DesignComparison {
  design_id: string; element_type: string; name: string; a: DesignRevisionSummary; b: DesignRevisionSummary;
  inputs: InputChange[]; results: ComparedResult[]; checks: ComparedCheck[]; quantities: ComparedAmount[]; steel: ComparedAmount[];
  counts: { changed: number; added: number; removed: number; same: number; worse: number; inputs: number };
}

export interface DashboardSummary {
  projects: { total: number; by_status: Record<string, number> };
  designs: { total: number; by_status: Record<string, number>; by_review: Record<string, number>; by_type: Record<string, number>; awaiting_approval: number };
  recent_designs: (Pick<DesignSummary, "id" | "project_id" | "element_type" | "name" | "status" | "review_status" | "revision" | "max_utilisation" | "designed_by_name" | "updated_at"> & { project_code: string; project_name: string })[];
  design_activity: { date: string; count: number }[];
  activity: { id: string; user_name: string; action: string; summary: string; entity_type: string; entity_id: string | null; created_at: string }[];
}
export interface SearchHit { kind: "project" | "design"; id: string; title: string; subtitle: string; project_id: string; element_type?: string }

// ----------------------------------------------------------------------------- quantity estimation

export interface SorBook { id: string; title: string; authority: string; state: string; year: number | null; source_name: string; created_at: string; item_count: number }
export interface SorItem { id: string; item_code: string; chapter: string; description: string; unit: string; rate: number }
/** A project's file (PLAT-012): what is recorded of it; the contents are fetched from /files/{id}/content. */
export interface StoredFile {
  id: string; project_id: string; name: string; description: string; media_type: string; size: number; sha256: string;
  uploaded_by_name: string; created_at: string; updated_at: string;
}
export interface FileListing { items: StoredFile[]; total_size: number; max_size: number }

/** Document control (PLAT-013). */
export type DocumentKind = "drawing" | "calculation" | "report" | "specification" | "schedule" | "other";
export type RevisionStatus = "preliminary" | "for_comments" | "for_approval" | "for_information" | "for_tender" | "for_construction" | "as_built";
export type TransmittalPurpose = "for_approval" | "for_comments" | "for_information" | "for_tender" | "for_construction" | "as_built" | "as_requested";
export interface FileBrief { id: string; name: string; media_type: string; size: number; sha256: string }
export interface SentOn { transmittal_id: string; reference: string; issued_at: string | null; to: string }
export type RevisionSource = { kind: "file" } | { kind: "design"; design_id: string; label: string; revision: number; review_status: string; approved_by_name: string };
export interface DocumentRevision {
  id: string; document_id: string; seq: number; code: string; status: RevisionStatus; revised_on: string; note: string; file: FileBrief; source: RevisionSource;
  created_by_name: string; created_at: string; current: boolean; sent: SentOn[];
}
/** A document of the register; named so as not to be taken for the browser's Document. */
export interface RegisterDocument {
  id: string; project_id: string; number: string; title: string; kind: DocumentKind; created_by_name: string; created_at: string; updated_at: string;
  current: DocumentRevision; revisions: DocumentRevision[]; next_code: string; sent: boolean;
}
export interface DocumentListing { items: RegisterDocument[]; suggested: Record<DocumentKind, string> }
export interface RevisionInput { code?: string; status: RevisionStatus; revised_on?: string; note: string; file_id?: string; design_id?: string }
export interface TransmittalItem {
  document_id: string | null; number: string; title: string; kind: DocumentKind; copies: number; revision_id: string | null; code: string;
  status: RevisionStatus; revised_on: string | null; file: FileBrief | null;
}
export interface Transmittal {
  id: string; project_id: string; number: number; reference: string; to_name: string; to_organisation: string; address: string;
  purpose: TransmittalPurpose; remarks: string; status: "draft" | "issued"; items: TransmittalItem[]; problems: string[]; prepared_by_name: string;
  issued_by_name: string; issued_at: string | null; received_by: string; received_on: string | null; receipt_recorded_by_name: string;
  created_at: string; updated_at: string;
}
export interface TransmittalSummary {
  id: string; number: number; reference: string; to: string; purpose: TransmittalPurpose; status: "draft" | "issued"; documents: number;
  issued_at: string | null; received_on: string | null; updated_at: string;
}

export interface SorImportResult { book: SorBook; imported: number; headings: number; skipped: string[] }

export type AnalysisKind = "material" | "labour" | "plant" | "sundries";
export interface AnalysisLine { kind: AnalysisKind; description: string; unit: string; quantity: number; rate: number; item_code?: string; book_title?: string }
export interface RepriceLine { description: string; item_code: string; old_rate: number; new_rate: number | null; schedule_unit: string; status: "repriced" | "same" | "missing" | "unit" }
export interface RepriceResult {
  book_id: string; book_title: string; applied: boolean; not_linked: number;
  analyses: { id: string; title: string; unit: string; old_rate: number; new_rate: number; lines: RepriceLine[] }[];
}
export interface RateAnalysisInput { title: string; unit: string; output_qty: number; water_pct: number; overheads_profit_pct: number; lines: AnalysisLine[] }
export interface RateAnalysis extends RateAnalysisInput { id: string; rate: number; result: Record<string, number | number[]>; updated_at: string }

export interface Measurement { description: string; nos: number; length: number | null; breadth: number | null; depth: number | null; deduct: boolean }
export interface RateSource { kind: "sor" | "analysis" | "manual"; sor_item_id?: string | null; book_title?: string; item_code?: string; analysis_id?: string | null }
/** A member's fixed quantities; a design's own lines go by their own keys (D104). */
export type MemberQuantityKey = "concrete_m3" | "formwork_m2" | "steel_kg" | "pcc_m3" | "excavation_m3" | "backfill_m3";
/** The link records the design's name (label) and the quantity's description (what) and unit as taken. */
export interface DesignLink { design_id: string; key: string; revision?: number | null; value?: number | null; label?: string; what?: string; unit?: string }
export interface EstimateItem {
  id: string; item_no: string; description: string; unit: string; rate: number; rate_source: RateSource;
  quantity_mode: "measured" | "design" | "direct"; quantity: number; measurements: Measurement[]; design: DesignLink | null;
}
export interface Addition { label: string; pct: number }
/** reasons: the reason for each deviation of this revision from the one before, by item identifier (EST-012). */
export interface EstimateDoc { items: EstimateItem[]; additions: Addition[]; reasons?: Record<string, string> }
/** What an item priced from a rate analysis is offered now (EST-010): the analysis's rate, and whether it differs where the units agree. */
export interface AnalysisNow { title: string; unit: string; rate: number; same_unit: boolean; changed: boolean }
export interface EstimateItemResult {
  id: string; no: string; quantity: number; amount: number; stale: boolean; lines?: number[]; design_now?: { revision: number; value: number } | null;
  rate_stale?: boolean; analysis_now?: AnalysisNow;
}
/** An item the revision added, changed or omitted against the revision before it, with the reason given (EST-012). */
export interface Deviation { item_id: string; kind: "added" | "changed" | "omitted"; no: string; description: string; change: number; reason: string | null }
export interface EstimateResult {
  items: EstimateItemResult[]; stale: number; stale_rates?: number;
  deviations?: { against: number; lines: Deviation[]; without_reason: number };
  abstract: { subtotal: number; additions: { label: string; pct: number; amount: number }[]; total: number; rounded: number };
}
export interface EstimateSummary {
  id: string; project_id: string; title: string; status: "draft" | "issued"; revision: number; total: number; item_count: number;
  prepared_by_name: string; issued_by_name: string; issued_at: string | null; updated_at: string;
}
export interface Estimate extends EstimateSummary { notes: string; doc: EstimateDoc; result: EstimateResult }
export interface DesignQuantities {
  design_id: string; name: string; element_type: string; title: string; revision: number; status: string;
  /** The members the design is for (STR-028): its quantities are for all of them. */
  members?: number; quantities: Partial<Record<MemberQuantityKey, number>>;
  /** The design's own lines, each with its description and unit (D104). */
  lines?: QuantityLine[];
}

export interface MbEntry {
  id: string; entry_no: number; item_id: string; measured_on: string; location: string; lines: Measurement[]; line_quantities: number[]; quantity: number;
  status: "recorded" | "checked"; measured_by_name: string; checked_by_name: string; checked_at: string | null; updated_at: string; billed: boolean; bill_no: number | null;
}
export interface MbEntryInput { item_id: string; measured_on: string; location: string; lines: Measurement[] }
export interface ItemProgress {
  item_id: string; no: string; description: string; unit: string; rate: number; in_estimate: boolean; estimated: number; measured: number; checked: number;
  balance: number; excess: number; percent: number | null; value_measured: number; value_checked: number; value_excess: number; entries: number;
}
export interface Deduction { label: string; pct: number }
export interface BillInput { kind: "running" | "final"; upto: string; premium_pct: number; deductions: Deduction[]; notes: string }
/** A revision in an estimate's history: an issued one as recorded, or the current one (EST-008). */
export interface EstimateRevisionSummary {
  revision: number; title: string; status: "draft" | "issued"; current: boolean; total: number; item_count: number;
  prepared_by_name: string; issued_by_name: string; issued_at: string | null; notes: string;
}
export interface EstimateHistory { estimate_id: string; title: string; revisions: EstimateRevisionSummary[]; not_kept: number[] }
export interface RevisionSide { no: string; quantity: number; rate: number; amount: number }
export interface CompareLine {
  item_id: string; kind: "added" | "omitted" | "changed" | "unchanged"; no: string; description: string; unit: string; unit_a: string | null;
  a: RevisionSide | null; b: RevisionSide | null; quantity_change: number | null; rate_change: number | null; change: number; excess: number; saving: number;
  /** The reasons the revisions between gave for this line's deviation (EST-012). */
  reason?: string | null;
}
export interface AbstractCompareLine { label: string; pct_a: number | null; pct_b: number | null; a: number | null; b: number | null; excess: number; saving: number }
export interface EstimateComparison {
  estimate_id: string; title: string; rev_a: number; rev_b: number; status_a: "draft" | "issued"; status_b: "draft" | "issued";
  lines: CompareLine[]; abstract: AbstractCompareLine[]; excess: number; saving: number; change: number; change_pct: number | null;
  counts: Record<"added" | "omitted" | "changed" | "unchanged", number>;
}

export interface BillSummary {
  id: string; estimate_id: string; number: number; kind: "running" | "final"; upto: string; status: "draft" | "passed"; net: number;
  prepared_by_name: string; passed_by_name: string; passed_at: string | null; updated_at: string;
}
export interface BillLine {
  item_id: string; no: string; description: string; unit: string; in_estimate: boolean; qty_upto: number; qty_prev: number; qty_this: number;
  rate: number; amount_upto: number; amount_prev: number; amount_this: number;
}
export interface BillFigures {
  lines: BillLine[]; value_upto: number; premium_pct: number; premium_upto: number; total_upto: number; total_prev: number; previous_bill: number | null;
  this_bill: number; deductions: (Deduction & { amount: number })[]; deducted: number; net: number; net_rounded: number; words: string;
}
export interface Bill extends BillSummary {
  premium_pct: number; deductions: Deduction[]; notes: string; figures: BillFigures; entries: number[]; left_out: number;
}
export interface MeasurementBook { estimate_id: string; open: boolean; closed: boolean; entries: MbEntry[]; items: ItemProgress[]; value_measured: number; value_checked: number; value_excess: number }

// ----------------------------------------------------------------------------- standards library

export type StandardStatus = "current" | "under_revision" | "superseded" | "withdrawn" | "not_checked";
export type StandardKind = "code_of_practice" | "specification" | "handbook" | "method_of_measurement" | "other";
export interface Amendment { no: string; date: string; note: string; clauses: string[] }
export interface StandardInput {
  designation: string; year: number | null; title: string; kind: StandardKind; body: string; committee: string; status: StandardStatus;
  reaffirmed: number | null; superseded_by: string; amendments: Amendment[]; checked_on: string | null; notes: string;
}
export interface Standard extends StandardInput {
  id: string; key: string; used_for: string; built_in: boolean; created_at: string; updated_at: string;
  cited_clauses: number; clause_entries: number; note_count: number;
  /** Its status wants checking again: relied on (current, under revision), and undated or checked over a year ago (STD-007). */
  check_due: boolean;
}
export interface ClauseRow { clause: string; title: string; has_summary: boolean; elements: string[]; note_count: number; amended_by: string[]; bookmarked: boolean }
export interface StandardDetail extends Standard { clauses: ClauseRow[]; bookmarked: boolean }
export interface StandardNote { id: string; standard_id: string; clause: string; body: string; author_id: string | null; author_name: string; created_at: string; updated_at: string; mine: boolean }
export interface StandardBookmark { id: string; standard_id: string; standard: string; standard_title: string; clause: string; clause_title: string; note: string; created_at: string }
export interface DesignCitation {
  design_id: string; name: string; element_type: string; element_title: string; project_id: string; project_code: string; project_name: string;
  status: "ok" | "not_ok" | "stopped"; review_status: "draft" | "approved"; details: string[]; titles: string[];
}
export interface ClauseDetail {
  standard: { id: string; key: string; title: string; status: StandardStatus; superseded_by: string };
  clause: string; title: string; summary: string; updated_by_name: string; updated_at: string | null;
  cited_by: { element_type: string; element_title: string }[]; uses: string[]; amended_by: Amendment[]; notes: StandardNote[];
  bookmark: StandardBookmark | null; designs: DesignCitation[]; designs_total: number; designs_scanned: number;
}
export interface StandardsImportResult { added: string[]; updated: string[]; skipped: string[] }
export interface BuiltInResult { added: string[]; present: string[] }
export interface StandardsSearchHit { standard_id: string; standard: string; clause: string; title: string; snippet: string; found_in: "standard" | "clause" | "note" | "engines" }
export interface ResolvedCitation { standard: string; clause: string; detail: string; standard_id: string | null; title: string; built_in: boolean }
