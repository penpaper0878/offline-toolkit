import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import MenuItem from "@mui/material/MenuItem";
import TextField from "@mui/material/TextField";
import { useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import type { ApiError } from "../api/client";
import type { Project } from "../api/types";
import { titleCase } from "../lib/format";
import { datesInOrder, JOB_NUMBER, PROJECT_STATUSES, PROJECT_TYPES, projectChanges, type ProjectChanges, type ProjectForm, projectForm, STATES } from "../lib/projects";

/**
 * Every detail of a project, edited in place. Only the fields that changed are passed to `onSave`; a refusal from the server is shown
 * against its field. Without `canWrite` the form is read only.
 */
export function ProjectSettingsForm({ project, canWrite, onSave, onCancel }: {
  project: Project;
  canWrite: boolean;
  onSave: (changes: ProjectChanges) => Promise<unknown>;
  onCancel: () => void;
}) {
  const [failure, setFailure] = useState("");
  const [saving, setSaving] = useState(false);
  const { register, control, handleSubmit, setError, formState: { errors } } = useForm<ProjectForm>({ defaultValues: projectForm(project) });
  // useWatch, not watch(): it re-renders through React, so the React compiler can still memoise this component.
  const changes = projectChanges(project, { ...projectForm(project), ...useWatch({ control }) });
  const changed = Object.keys(changes).length > 0;
  const ro = !canWrite;

  const submit = handleSubmit(async (f) => {
    setFailure("");
    setSaving(true);
    try {
      await onSave(projectChanges(project, f));
    } catch (e) {
      const err = e as ApiError;
      for (const d of err.details ?? []) if (d.field) setError(d.field as keyof ProjectForm, { message: d.message });
      setFailure(err.message);
    } finally {
      setSaving(false);
    }
  });

  return (
    <form onSubmit={submit} noValidate aria-label="Project details">
      <div className="p-4 grid grid-cols-1 md:grid-cols-2 gap-3">
        {failure && <Alert severity="error" className="md:col-span-2">{failure}</Alert>}
        {ro && <Alert severity="info" className="md:col-span-2">Your role can view this project but not change it.</Alert>}
        <TextField label="Job number" disabled={ro} {...register("code", {
          validate: (v) => !v.trim() ? "Enter the job number." : JOB_NUMBER.test(v.trim()) ? true : "Letters, digits, spaces and . _ / - only.",
        })} error={!!errors.code} helperText={errors.code?.message ?? "Unique within the organisation; reports and drawings carry it from their next download"} />
        <Controller name="project_type" control={control} render={({ field }) => (
          <TextField label="Type" select disabled={ro} {...field}>{PROJECT_TYPES.map((t) => <MenuItem key={t} value={t}>{titleCase(t)}</MenuItem>)}</TextField>
        )} />
        <TextField label="Project name" className="md:col-span-2" disabled={ro} {...register("name", {
          validate: (v) => v.trim().length >= 2 || "Enter the project name.",
        })} error={!!errors.name} helperText={errors.name?.message} />
        <TextField label="Client" disabled={ro} {...register("client")} error={!!errors.client} helperText={errors.client?.message} />
        <TextField label="Location" disabled={ro} {...register("location")} error={!!errors.location} helperText={errors.location?.message} />
        <Controller name="state" control={control} render={({ field }) => (
          <TextField label="State or union territory" select disabled={ro} {...field}>
            <MenuItem value="">Not set</MenuItem>
            {STATES.map((s) => <MenuItem key={s} value={s}>{s}</MenuItem>)}
          </TextField>
        )} />
        <Controller name="status" control={control} render={({ field }) => (
          <TextField label="Status" select disabled={ro} {...field}>{PROJECT_STATUSES.map((t) => <MenuItem key={t} value={t}>{titleCase(t)}</MenuItem>)}</TextField>
        )} />
        <TextField label="Start date" type="date" disabled={ro} {...register("start_date")} slotProps={{ inputLabel: { shrink: true } }}
          error={!!errors.start_date} helperText={errors.start_date?.message} />
        <TextField label="End date" type="date" disabled={ro} {...register("end_date", {
          validate: (v, f) => datesInOrder(f.start_date, v) || "The end date is before the start date.",
        })} slotProps={{ inputLabel: { shrink: true } }} error={!!errors.end_date} helperText={errors.end_date?.message} />
        <TextField label="Description" className="md:col-span-2" multiline minRows={3} disabled={ro} {...register("description", {
          maxLength: { value: 4000, message: "Not more than 4000 characters." },
        })} error={!!errors.description} helperText={errors.description?.message ?? "Scope, contract or sanction reference, anything the team should know"} />
      </div>
      <div className="flex justify-end gap-2 px-4 pb-4">
        <Button onClick={onCancel}>{changed ? "Discard changes" : "Back to project"}</Button>
        {canWrite && <Button type="submit" variant="contained" disabled={!changed || saving}>Save changes</Button>}
      </div>
    </form>
  );
}
