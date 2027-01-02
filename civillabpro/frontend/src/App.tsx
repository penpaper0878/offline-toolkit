import CircularProgress from "@mui/material/CircularProgress";
import { lazy, Suspense, useEffect, useState } from "react";
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { refreshSession } from "./api/client";
import { useMe } from "./api/hooks";
import { LoginPage } from "./pages/LoginPage";
import { OrganisationPage } from "./pages/OrganisationPage";
import { ProjectDetailPage } from "./pages/ProjectDetailPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { SeweragePage } from "./pages/SeweragePage";
import { StructuralPage } from "./pages/StructuralPage";
import { WaterPage } from "./pages/WaterPage";
import { AppShell } from "./shell/AppShell";
import { useAuth } from "./stores/auth";

// The heavier screens (charts, the docking workspace) load on demand so sign-in stays light.
const DashboardPage = lazy(() => import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage })));
const DesignWorkspacePage = lazy(() => import("./pages/DesignWorkspacePage").then((m) => ({ default: m.DesignWorkspacePage })));
const UsersPage = lazy(() => import("./pages/UsersPage").then((m) => ({ default: m.UsersPage })));
const AccountPage = lazy(() => import("./pages/AccountPage").then((m) => ({ default: m.AccountPage })));
const DataPage = lazy(() => import("./pages/DataPage").then((m) => ({ default: m.DataPage })));
const EstimationPage = lazy(() => import("./pages/EstimationPage").then((m) => ({ default: m.EstimationPage })));
const EstimatePage = lazy(() => import("./pages/EstimatePage").then((m) => ({ default: m.EstimatePage })));
const MeasurementBookPage = lazy(() => import("./pages/MeasurementBookPage").then((m) => ({ default: m.MeasurementBookPage })));
const EstimateHistoryPage = lazy(() => import("./pages/EstimateHistoryPage").then((m) => ({ default: m.EstimateHistoryPage })));
const BillPage = lazy(() => import("./pages/BillPage").then((m) => ({ default: m.BillPage })));
const DocumentPage = lazy(() => import("./pages/DocumentPage").then((m) => ({ default: m.DocumentPage })));
const TransmittalPage = lazy(() => import("./pages/TransmittalPage").then((m) => ({ default: m.TransmittalPage })));
const StandardsPage = lazy(() => import("./pages/StandardsPage").then((m) => ({ default: m.StandardsPage })));
const StandardPage = lazy(() => import("./pages/StandardPage").then((m) => ({ default: m.StandardPage })));
const ClausePage = lazy(() => import("./pages/ClausePage").then((m) => ({ default: m.ClausePage })));
const CitePage = lazy(() => import("./pages/CitePage").then((m) => ({ default: m.CitePage })));
const ForgotPasswordPage = lazy(() => import("./pages/ForgotPasswordPage").then((m) => ({ default: m.ForgotPasswordPage })));
const SetPasswordPage = lazy(() => import("./pages/SetPasswordPage").then((m) => ({ default: m.SetPasswordPage })));
const SsoPage = lazy(() => import("./pages/SsoPage").then((m) => ({ default: m.SsoPage })));
const ProjectSettingsPage = lazy(() => import("./pages/ProjectSettingsPage").then((m) => ({ default: m.ProjectSettingsPage })));

const Splash = ({ label }: { label: string }) => (
  <div className="h-full flex flex-col items-center justify-center gap-3 text-[var(--clp-ink-2)]"><CircularProgress size={22} /><span>{label}</span></div>
);

/** Resumes the session from its cookie, loads the profile, then renders the protected routes. */
function RequireAuth() {
  const { accessToken, session, me, setMe } = useAuth();
  const location = useLocation();
  const [restoring, setRestoring] = useState(!accessToken && session);
  useEffect(() => {
    if (!accessToken && session) void refreshSession().finally(() => setRestoring(false));
  }, [accessToken, session]);
  const profile = useMe(!!accessToken);
  useEffect(() => { if (profile.data) setMe(profile.data); }, [profile.data, setMe]);

  if (restoring) return <Splash label="Restoring your session" />;
  if (!accessToken) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (!me) return profile.isError ? <div className="p-8 text-[var(--clp-bad)]" role="alert">Your profile could not be loaded. {(profile.error as Error).message}</div> : <Splash label="Loading your workspace" />;
  return <Outlet />;
}

function RequirePermission({ permission }: { permission: string }) {
  const can = useAuth((s) => s.can);
  return can(permission) ? <Outlet /> : <div className="p-8" role="alert">Your role does not include this area.</div>;
}

export function App() {
  return (
    <Suspense fallback={<Splash label="Loading" />}>
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      {/* Where invitation and reset links land (IDN-014); the token is in the fragment. */}
      <Route path="/set-password" element={<SetPasswordPage />} />
      {/* Where single sign-on lands from the provider (IDN-013); the one-time ticket is in the fragment. */}
      <Route path="/sso" element={<SsoPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppShell />}>
          <Route index element={<DashboardPage />} />
          <Route path="projects" element={<ProjectsPage />} />
          <Route path="projects/:projectId" element={<ProjectDetailPage />} />
          <Route path="projects/:projectId/settings" element={<ProjectSettingsPage />} />
          <Route path="projects/:projectId/designs/new/:elementType" element={<DesignWorkspacePage />} />
          <Route path="designs/:designId" element={<DesignWorkspacePage />} />
          <Route path="structural" element={<StructuralPage />} />
          <Route path="water" element={<WaterPage />} />
          <Route path="sewerage" element={<SeweragePage />} />
          <Route path="estimation" element={<EstimationPage />} />
          <Route path="estimates/:estimateId" element={<EstimatePage />} />
          <Route path="estimates/:estimateId/measurement-book" element={<MeasurementBookPage />} />
          <Route path="estimates/:estimateId/history" element={<EstimateHistoryPage />} />
          <Route path="bills/:billId" element={<BillPage />} />
          <Route path="documents/:documentId" element={<DocumentPage />} />
          <Route path="transmittals/:transmittalId" element={<TransmittalPage />} />
          <Route path="standards" element={<StandardsPage />} />
          <Route path="standards/cite" element={<CitePage />} />
          <Route path="standards/:standardId" element={<StandardPage />} />
          <Route path="standards/:standardId/clauses/:clause" element={<ClausePage />} />
          <Route path="account" element={<AccountPage />} />
          <Route element={<RequirePermission permission="user:manage" />}>
            <Route path="admin/users" element={<UsersPage />} />
          </Route>
          <Route element={<RequirePermission permission="org:manage" />}>
            <Route path="admin/organisation" element={<OrganisationPage />} />
          </Route>
          <Route element={<RequirePermission permission="project:write" />}>
            <Route path="admin/data" element={<DataPage />} />
          </Route>
          <Route path="*" element={<div className="p-8">This page does not exist. Use the sidebar or press Ctrl K.</div>} />
        </Route>
      </Route>
    </Routes>
    </Suspense>
  );
}
