import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import type { Project } from "../api/types";
import { datesInOrder, projectChanges, projectForm, projectPeriod } from "../lib/projects";
import { ProjectSettingsForm } from "./ProjectSettingsForm";

const PROJECT: Project = {
  id: "p1", code: "SC-2026-014", name: "Ward 12 Community Hall", client: "Municipal Corporation", location: "Rajkot", state: "Gujarat",
  project_type: "building", status: "active", description: "", start_date: "2026-04-01", end_date: null,
  created_at: "2026-04-01T09:00:00Z", updated_at: "2026-04-02T09:00:00Z", design_count: 3, restricted: false,
};

describe("project changes", () => {
  it("sends only the fields that changed, trimmed, with a blank date as null", () => {
    const f = projectForm(PROJECT);
    expect(projectChanges(PROJECT, f)).toEqual({});
    expect(projectChanges(PROJECT, { ...f, client: "  Municipal Corporation " })).toEqual({});
    expect(projectChanges(PROJECT, { ...f, code: " SC-2026-014A", status: "on_hold", start_date: "", description: "Two storeys\n" }))
      .toEqual({ code: "SC-2026-014A", status: "on_hold", start_date: null, description: "Two storeys" });
    expect(projectChanges(PROJECT, { ...f, client: "" })).toEqual({ client: "" });
  });

  it("orders the dates and puts the period in words", () => {
    expect([datesInOrder("2026-04-01", "2026-03-31"), datesInOrder("2026-04-01", "2026-04-01"), datesInOrder("", "2026-01-01"), datesInOrder("2026-04-01", "")])
      .toEqual([false, true, true, true]);
    expect(projectPeriod("2026-04-01", null)).toMatch(/^From 01 Apr 2026$/);
    expect(projectPeriod(null, "2026-12-31")).toMatch(/^Until 31 Dec 2026$/);
    expect(projectPeriod("2026-04-01", "2026-12-31")).toBe("01 Apr 2026 to 31 Dec 2026");
    expect(projectPeriod(null, null)).toBe("");
  });
});

describe("project settings form", () => {
  const setup = (onSave = vi.fn().mockResolvedValue(undefined), canWrite = true) => {
    render(<ProjectSettingsForm project={PROJECT} canWrite={canWrite} onSave={onSave} onCancel={() => {}} />);
    return onSave;
  };
  const save = () => screen.getByRole("button", { name: "Save changes" });

  it("saves only what was edited", async () => {
    const onSave = setup();
    expect(save()).toBeDisabled();
    expect(screen.getByRole("button", { name: "Back to project" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Client"), { target: { value: "Rajkot Municipal Corporation" } });
    fireEvent.change(screen.getByLabelText("Description"), { target: { value: "Two storeys, 600 seats" } });
    expect(save()).toBeEnabled();
    expect(screen.getByRole("button", { name: "Discard changes" })).toBeInTheDocument();
    fireEvent.click(save());
    await waitFor(() => expect(onSave).toHaveBeenCalledWith({ client: "Rajkot Municipal Corporation", description: "Two storeys, 600 seats" }));
  });

  it("checks the job number, the name and the dates before saving", async () => {
    const onSave = setup();
    fireEvent.change(screen.getByLabelText("Job number"), { target: { value: "-14" } });
    fireEvent.change(screen.getByLabelText("Project name"), { target: { value: " " } });
    fireEvent.change(screen.getByLabelText("End date"), { target: { value: "2026-03-31" } });
    fireEvent.click(save());
    expect(await screen.findByText("Letters, digits, spaces and . _ / - only.")).toBeInTheDocument();
    expect(screen.getByText("Enter the project name.")).toBeInTheDocument();
    expect(screen.getByText("The end date is before the start date.")).toBeInTheDocument();
    expect(onSave).not.toHaveBeenCalled();
  });

  it("shows the server's refusal against its field", async () => {
    setup(vi.fn().mockRejectedValue(new ApiError(409, "conflict", "Job number SC-2026-015 is already in use.", [{ field: "code", message: "Already in use." }])));
    fireEvent.change(screen.getByLabelText("Job number"), { target: { value: "SC-2026-015" } });
    fireEvent.click(save());
    expect(await screen.findByText("Job number SC-2026-015 is already in use.")).toBeInTheDocument();
    expect(screen.getByText("Already in use.")).toBeInTheDocument();
    expect(save()).toBeEnabled();
  });

  it("is read only without the right to change projects", () => {
    setup(vi.fn(), false);
    expect(screen.getByText("Your role can view this project but not change it.")).toBeInTheDocument();
    expect(screen.getByLabelText("Job number")).toBeDisabled();
    expect(screen.getByLabelText("Description")).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Save changes" })).toBeNull();
  });
});
