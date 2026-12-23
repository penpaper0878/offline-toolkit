import ArrowBackOutlined from "@mui/icons-material/ArrowBackOutlined";
import Button from "@mui/material/Button";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type ApiError } from "../api/client";
import { useEstimates, useInvalidatingMutation, useProject, useProjectAccess, useUsers } from "../api/hooks";
import type { Project, ProjectAccess, ProjectAccessChange } from "../api/types";
import { Card, PageHeader } from "../components/Card";
import { ProjectAccessPanel } from "../components/ProjectAccess";
import { ProjectSettingsForm } from "../components/ProjectSettingsForm";
import { fmtDateTime } from "../lib/format";
import type { ProjectChanges } from "../lib/projects";
import { useTab } from "../shell/hooks";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";

/** The details of one project, edited in place, its record, and the one place it can be deleted from. */
export function ProjectSettingsPage() {
  const { projectId } = useParams();
  const project = useProject(projectId);
  const estimates = useEstimates(projectId);
  const access = useProjectAccess(projectId);
  const users = useUsers(!!access.data?.can_manage);
  const can = useAuth((s) => s.can);
  const notify = useUi((s) => s.notify);
  const navigate = useNavigate();
  useTab(project.data ? `${project.data.code} settings` : undefined);

  const save = useInvalidatingMutation((changes: ProjectChanges) => api<Project>(`/projects/${projectId}`, { method: "PATCH", body: changes }));
  const remove = useInvalidatingMutation(() => api<void>(`/projects/${projectId}`, { method: "DELETE" }), () => ["project", projectId]);
  const setAccess = useInvalidatingMutation((change: ProjectAccessChange) =>
    api<ProjectAccess>(`/projects/${projectId}/access`, { method: "PUT", body: change }));

  if (project.error) return <div className="p-6 text-[var(--clp-bad)]" role="alert">{(project.error as Error).message} <Link to="/projects">Back to projects</Link></div>;
  if (!project.data) return <div className="p-6 text-[var(--clp-ink-3)]">Loading project</div>;
  const p = project.data;
  const back = `/projects/${p.id}`;
  const count = estimates.data?.length ?? 0;

  return (
    <div className="p-5 max-w-[1200px] mx-auto">
      <PageHeader title="Project settings" subtitle={`${p.code}  ${p.name}`}>
        <Button startIcon={<ArrowBackOutlined />} component={Link} to={back}>Back to project</Button>
      </PageHeader>
      <div className="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-3 items-start">
        <Card title="Details">
          <ProjectSettingsForm key={p.id} project={p} canWrite={can("project:write")} onCancel={() => navigate(back)}
            onSave={(changes) => save.mutateAsync(changes).then((u) => { notify(`Project ${u.code} saved`, "success"); navigate(back); })} />
        </Card>
        <div className="flex flex-col gap-3">
          <Card title="Record">
            <dl className="p-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-[13px]">
              <dt className="text-[var(--clp-ink-3)]">Created</dt><dd className="m-0">{fmtDateTime(p.created_at)}</dd>
              <dt className="text-[var(--clp-ink-3)]">Last changed</dt><dd className="m-0">{fmtDateTime(p.updated_at)}</dd>
              <dt className="text-[var(--clp-ink-3)]">Designs</dt><dd className="m-0 num">{p.design_count}</dd>
              <dt className="text-[var(--clp-ink-3)]">Estimates</dt><dd className="m-0 num">{estimates.isLoading ? "-" : count}</dd>
            </dl>
            <p className="px-4 pb-4 m-0 text-[12px] text-[var(--clp-ink-3)]">Every change is entered in the audit log with the value it replaced.</p>
          </Card>
          <Card title="Access">
            {access.data ? (
              <ProjectAccessPanel key={`${access.data.restricted}:${access.data.members.map((m) => m.user_id).join(",")}`} access={access.data} users={users.data}
                onSave={(change) => setAccess.mutateAsync(change).then(() => notify(`Access to ${p.code} saved`, "success"))} />
            ) : (
              <div className="p-4 text-[13px] text-[var(--clp-ink-3)]">{access.error ? (access.error as Error).message : "Loading access"}</div>
            )}
          </Card>
          {can("project:delete") && (
            <Card title="Delete project">
              <div className="p-4 flex flex-col gap-3 text-[13px]">
                <span>Deletes the project with its {p.design_count} design(s), their revisions, and its {count} estimate(s), measurements and bills. This cannot be undone; export the project first to keep a copy.</span>
                <Button color="error" variant="outlined" className="self-start" disabled={remove.isPending} onClick={() => {
                  if (window.confirm(`Delete project ${p.code}, its ${p.design_count} design(s) and its ${count} estimate(s)? This cannot be undone.`)) {
                    remove.mutate(undefined, {
                      onSuccess: () => { notify(`Project ${p.code} deleted`, "success"); navigate("/projects"); },
                      onError: (e) => notify((e as ApiError).message, "error"),
                    });
                  }
                }}>Delete project</Button>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
