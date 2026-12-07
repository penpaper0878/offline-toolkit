import type { Project } from "../api/types";
import { fmtDate } from "./format";

/** The editable details of a project, as the settings form holds them: every value a string, a blank date "". */
export type ProjectForm = Pick<Project, "code" | "name" | "client" | "location" | "state" | "project_type" | "status" | "description"> & {
  start_date: string;
  end_date: string;
};

export const PROJECT_TYPES = ["building", "water_supply", "sewerage", "highway", "bridge", "irrigation", "industrial", "other"];
export const PROJECT_STATUSES = ["planning", "active", "on_hold", "completed"];
export const STATES = ["Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
  "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh",
  "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry"];

export const JOB_NUMBER = /^[A-Za-z0-9][A-Za-z0-9 _./-]*$/;

export function projectForm(p: Project): ProjectForm {
  return {
    code: p.code, name: p.name, client: p.client, location: p.location, state: p.state, project_type: p.project_type, status: p.status,
    description: p.description, start_date: p.start_date ?? "", end_date: p.end_date ?? "",
  };
}

export type ProjectChanges = Partial<Record<keyof ProjectForm, string | null>>;

/** The fields that differ from the project as loaded, texts trimmed and a blank date sent as null; an empty object means nothing to save. */
export function projectChanges(p: Project, f: ProjectForm): ProjectChanges {
  const was = projectForm(p);
  const out: ProjectChanges = {};
  for (const key of Object.keys(was) as (keyof ProjectForm)[]) {
    const now = (f[key] ?? "").trim();
    if (now === was[key]) continue;
    out[key] = (key === "start_date" || key === "end_date") && now === "" ? null : now;
  }
  return out;
}

/** The end date must not come before the start date; both are ISO dates, so they compare as text. */
export function datesInOrder(start: string, end: string): boolean {
  return !start || !end || end >= start;
}

/** The period of a project in words, from whichever of its dates are set. */
export function projectPeriod(start: string | null, end: string | null): string {
  if (start && end) return `${fmtDate(start)} to ${fmtDate(end)}`;
  if (start) return `From ${fmtDate(start)}`;
  if (end) return `Until ${fmtDate(end)}`;
  return "";
}
