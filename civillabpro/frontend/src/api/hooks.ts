import { keepPreviousData, type Query, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, dataUrl } from "./client";
import type {
  AuthOptions, Bill, BillSummary, DashboardSummary, Design, DesignComparison, DesignHistory, DesignQuantities, DesignRevision, MeasurementBook, DesignResult, DesignSummary, ElementSpec, Estimate, EstimateComparison, EstimateDoc, EstimateHistory, EstimateResult, EstimateSummary, FileListing, Me, Project, DocumentListing, RegisterDocument, Transmittal, TransmittalSummary,
  PermissionInfo, ProjectAccess, ProjectPage, RateAnalysis, ResolvedCitation, RoleInfo, SearchHit, SorBook, SorItem, Standard, StandardBookmark, StandardDetail, StandardsSearchHit,
  ClauseDetail, Organization, User,
} from "./types";

export const keys = {
  me: ["me"] as const,
  dashboard: ["dashboard"] as const,
  projects: (q = "", status = "") => ["projects", q, status] as const,
  project: (id: string) => ["project", id] as const,
  designs: (projectId: string) => ["designs", projectId] as const,
  design: (id: string) => ["design", id] as const,
  elements: ["elements"] as const,
  users: ["users"] as const,
};

export const useMe = (enabled: boolean) => useQuery({ queryKey: keys.me, queryFn: () => api<Me>("/auth/me"), enabled, staleTime: 5 * 60_000 });
/** What the sign-in page may offer: signing up, and a reset link by mail (IDN-014). Public, so it is asked without a token. */
export const useAuthOptions = () => useQuery({ queryKey: ["auth-options"], queryFn: () => api<AuthOptions>("/auth/options", { auth: false }), staleTime: Infinity });
export const useOrganization = () => useQuery({ queryKey: ["organization"], queryFn: () => api<Organization>("/organization") });
/** The organisation's logo as a data URL, fetched once for each logo (its digest names it); none without a digest. */
export const useOrgLogo = (digest: string | null | undefined) => useQuery({
  queryKey: ["organization-logo", digest], queryFn: () => dataUrl("/organization/logo"), enabled: !!digest, staleTime: Infinity,
});
export const useDashboard = () => useQuery({ queryKey: keys.dashboard, queryFn: () => api<DashboardSummary>("/dashboard/summary") });

export function useProjects(q = "", status = "") {
  const params = new URLSearchParams({ limit: "200" });
  if (q) params.set("q", q);
  if (status) params.set("status", status);
  return useQuery({ queryKey: keys.projects(q, status), queryFn: () => api<ProjectPage>(`/projects?${params}`), placeholderData: keepPreviousData });
}
export const useProject = (id: string | undefined) =>
  useQuery({ queryKey: keys.project(id ?? ""), queryFn: () => api<Project>(`/projects/${id}`), enabled: !!id });
/** Who opens the project; under the project's key, so a change of access refreshes it with the project. */
export const useProjectAccess = (id: string | undefined) =>
  useQuery({ queryKey: [...keys.project(id ?? ""), "access"], queryFn: () => api<ProjectAccess>(`/projects/${id}/access`), enabled: !!id });
export const useDesigns = (projectId: string | undefined) =>
  useQuery({ queryKey: keys.designs(projectId ?? ""), queryFn: () => api<DesignSummary[]>(`/projects/${projectId}/designs`), enabled: !!projectId });
/** The project's files, newest first (PLAT-012). */
export const useProjectFiles = (projectId: string | undefined) =>
  useQuery({ queryKey: ["files", projectId ?? ""], queryFn: () => api<FileListing>(`/projects/${projectId}/files`), enabled: !!projectId });
/** The project's document register and its transmittals (PLAT-013). */
export const useDocuments = (projectId: string | undefined) =>
  useQuery({ queryKey: ["documents", projectId ?? ""], queryFn: () => api<DocumentListing>(`/projects/${projectId}/documents`), enabled: !!projectId });
export const useDocument = (id: string | undefined) =>
  useQuery({ queryKey: ["document", id ?? ""], queryFn: () => api<RegisterDocument>(`/documents/${id}`), enabled: !!id });
export const useTransmittals = (projectId: string | undefined) =>
  useQuery({ queryKey: ["transmittals", projectId ?? ""], queryFn: () => api<TransmittalSummary[]>(`/projects/${projectId}/transmittals`), enabled: !!projectId });
export const useTransmittal = (id: string | undefined) =>
  useQuery({ queryKey: ["transmittal", id ?? ""], queryFn: () => api<Transmittal>(`/transmittals/${id}`), enabled: !!id });
export const useDesign = (id: string | undefined) =>
  useQuery({ queryKey: keys.design(id ?? ""), queryFn: () => api<Design>(`/designs/${id}`), enabled: !!id });
/** A design's revisions, newest first; under the design's key, so a save refreshes it. */
export const useDesignHistory = (id: string | undefined) =>
  useQuery({ queryKey: [...keys.design(id ?? ""), "history"], queryFn: () => api<DesignHistory>(`/designs/${id}/history`), enabled: !!id });
/** One revision with its inputs and result. A superseded revision never changes; the current one is refreshed with the design. */
export const useDesignRevision = (id: string | undefined, rev: number | undefined) =>
  useQuery({ queryKey: [...keys.design(id ?? ""), "revision", rev], queryFn: () => api<DesignRevision>(`/designs/${id}/revisions/${rev}`), enabled: !!id && rev !== undefined });
/** Two recorded revisions side by side (STR-027); refreshed with the design, as an approval changes a revision's review. */
export const useDesignComparison = (id: string | undefined, a: number | undefined, b: number | undefined) =>
  useQuery({ queryKey: [...keys.design(id ?? ""), "compare", a, b], queryFn: () => api<DesignComparison>(`/designs/${id}/compare?a=${a}&b=${b}`),
    enabled: !!id && a !== undefined && b !== undefined && a !== b });
export const useElements = () => useQuery({ queryKey: keys.elements, queryFn: () => api<ElementSpec[]>("/structural/elements"), staleTime: Infinity });
export const useUsers = (enabled = true) => useQuery({ queryKey: keys.users, queryFn: () => api<User[]>("/users"), enabled });
export const useRoles = () => useQuery({ queryKey: ["roles"], queryFn: () => api<RoleInfo[]>("/users/roles"), staleTime: Infinity });
/** Every permission a role may hold, by group (IDN-011): fixed in code, so read once. */
export const usePermissions = () => useQuery({ queryKey: ["permissions"], queryFn: () => api<PermissionInfo[]>("/users/permissions"), staleTime: Infinity });

/** Live calculation: one request per distinct set of inputs, the previous result stays on screen meanwhile. */
export function useCalculation(elementType: string | undefined, inputs: Record<string, unknown> | null) {
  return useQuery({
    queryKey: ["calculate", elementType, inputs],
    queryFn: ({ signal }) => api<DesignResult>(`/structural/${elementType}/calculate`, { method: "POST", body: inputs, signal }),
    enabled: !!elementType && inputs !== null,
    placeholderData: keepPreviousData,
    retry: false,
    staleTime: Infinity,
    gcTime: 60_000,
  });
}

export function useSearch(q: string) {
  return useQuery({
    queryKey: ["search", q],
    queryFn: ({ signal }) => api<SearchHit[]>(`/search?q=${encodeURIComponent(q)}`, { signal }),
    enabled: q.trim().length >= 2,
    placeholderData: keepPreviousData,
  });
}

/** Mutation that refreshes everything a change to projects or designs can touch. */
/** A mutation that, once done, marks the cached lists and records stale so that the screens showing them fetch them again. `gone` gives
 *  the start of the query key of a record the mutation deleted: it is not fetched again, which would only be answered "not found"
 *  while its page closes. */
export function useInvalidatingMutation<TIn, TOut>(fn: (input: TIn) => Promise<TOut>, gone?: (input: TIn) => readonly unknown[]) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (_out, input) => {
      const g = gone?.(input);
      const predicate = g ? (q: Query) => !g.every((k, i) => q.queryKey[i] === k) : undefined;
      for (const key of ["projects", "project", "designs", "design", "dashboard", "users", "search", "estimates", "estimate", "sor-books", "rate-analyses", "measurement-book", "bills", "bill", "standards", "standard", "files", "documents", "document", "transmittals", "transmittal", "roles"]) {
        void qc.invalidateQueries({ queryKey: [key], predicate });
      }
    },
  });
}

// ----------------------------------------------------------------------------- quantity estimation

export const useSorBooks = () => useQuery({ queryKey: ["sor-books"], queryFn: () => api<SorBook[]>("/sor-books") });
export function useSorItems(bookId: string, q: string) {
  const params = new URLSearchParams({ q, limit: "100" });
  return useQuery({ queryKey: ["sor-books", bookId, "items", q], queryFn: () => api<{ items: SorItem[]; total: number }>(`/sor-books/${bookId}/items?${params}`),
    enabled: !!bookId, placeholderData: keepPreviousData });
}
export const useRateAnalyses = () => useQuery({ queryKey: ["rate-analyses"], queryFn: () => api<RateAnalysis[]>("/rate-analyses") });
export const useEstimates = (projectId?: string) => useQuery({
  queryKey: ["estimates", projectId ?? "all"], queryFn: () => api<EstimateSummary[]>(projectId ? `/projects/${projectId}/estimates` : "/estimates") });
export const useEstimate = (id: string | undefined) => useQuery({ queryKey: ["estimate", id ?? ""], queryFn: () => api<Estimate>(`/estimates/${id}`), enabled: !!id });
export const useDesignQuantities = (projectId: string | undefined) => useQuery({
  queryKey: ["designs", projectId ?? "", "quantities"], queryFn: () => api<DesignQuantities[]>(`/projects/${projectId}/design-quantities`), enabled: !!projectId });

/** The quantities, amounts and abstract of the document being edited, worked out by the server without saving it. */
export function useEstimatePreview(id: string | undefined, doc: EstimateDoc | null) {
  return useQuery({
    queryKey: ["estimate-preview", id, doc],
    queryFn: ({ signal }) => api<EstimateResult>(`/estimates/${id}/preview`, { method: "POST", body: doc, signal }),
    enabled: !!id && doc !== null, placeholderData: keepPreviousData, retry: false,
  });
}
export const useMeasurementBook = (estimateId: string | undefined) => useQuery({
  queryKey: ["measurement-book", estimateId ?? ""], queryFn: () => api<MeasurementBook>(`/estimates/${estimateId}/measurement-book`), enabled: !!estimateId });
export const useEstimateHistory = (estimateId: string | undefined) => useQuery({
  queryKey: ["estimate", estimateId ?? "", "history"], queryFn: () => api<EstimateHistory>(`/estimates/${estimateId}/history`), enabled: !!estimateId });
export const useEstimateComparison = (estimateId: string | undefined, a: number | null, b: number | null) => useQuery({
  queryKey: ["estimate", estimateId ?? "", "compare", a, b], queryFn: () => api<EstimateComparison>(`/estimates/${estimateId}/compare?a=${a}&b=${b}`),
  enabled: !!estimateId && a !== null && b !== null && a !== b });
export const useBills = (estimateId: string | undefined) => useQuery({
  queryKey: ["bills", estimateId ?? ""], queryFn: () => api<BillSummary[]>(`/estimates/${estimateId}/bills`), enabled: !!estimateId });
export const useBill = (billId: string | undefined) => useQuery({
  queryKey: ["bill", billId ?? ""], queryFn: () => api<Bill>(`/bills/${billId}`), enabled: !!billId });

// ----------------------------------------------------------------------------- standards library

export const useStandards = () => useQuery({ queryKey: ["standards"], queryFn: () => api<Standard[]>("/standards") });
export const useStandard = (id: string | undefined) => useQuery({
  queryKey: ["standard", id ?? ""], queryFn: () => api<StandardDetail>(`/standards/${id}`), enabled: !!id });
export const useStandardClause = (id: string | undefined, clause: string) => useQuery({
  queryKey: ["standard", id ?? "", "clause", clause],
  queryFn: () => api<ClauseDetail>(`/standards/${id}/clause?${new URLSearchParams({ key: clause })}`), enabled: !!id });
export const useStandardBookmarks = () => useQuery({ queryKey: ["standards", "bookmarks"], queryFn: () => api<StandardBookmark[]>("/standards/bookmarks") });
export const useStandardsSearch = (q: string, enabled = true) => useQuery({
  queryKey: ["standards", "search", q], placeholderData: keepPreviousData, enabled: enabled && q.trim().length >= 2,
  queryFn: () => api<{ hits: StandardsSearchHit[]; total: number }>(`/standards/search?${new URLSearchParams({ q: q.trim() })}`) });
export const useResolveRef = (ref: string) => useQuery({
  queryKey: ["standards", "resolve", ref], enabled: !!ref,
  queryFn: () => api<{ ref: string; citations: ResolvedCitation[] }>(`/standards/resolve?${new URLSearchParams({ ref })}`) });
