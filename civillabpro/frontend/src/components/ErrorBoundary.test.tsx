import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ErrorBoundary } from "./ErrorBoundary";

let broken = true;
function Beam() {
  if (broken) throw new TypeError("Cannot read properties of undefined (reading 'spans')");
  return <p>Beam B1</p>;
}

describe("ErrorBoundary", () => {
  it("shows what failed, reports it with where it happened, and recovers on Try again", () => {
    const quiet = vi.spyOn(console, "error").mockImplementation(() => undefined); // React logs the caught error
    const report = vi.fn(() => true);
    broken = true;
    render(<ErrorBoundary report={report}><Beam /></ErrorBoundary>);
    expect(screen.getByRole("alert")).toHaveTextContent("This screen stopped working");
    expect(screen.getByText("Cannot read properties of undefined (reading 'spans')")).toBeInTheDocument();
    expect(screen.getByText(/written to the server's log/)).toBeInTheDocument();
    expect(report).toHaveBeenCalledTimes(1);
    const [error, component] = report.mock.calls[0] as unknown as [Error, string];
    expect(error).toBeInstanceOf(TypeError);
    expect(component).toContain("Beam");
    broken = false;
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(screen.getByText("Beam B1")).toBeInTheDocument();
    quiet.mockRestore();
  });

  it("does not claim a report it did not send", () => {
    const quiet = vi.spyOn(console, "error").mockImplementation(() => undefined);
    broken = true;
    render(<ErrorBoundary report={() => false}><Beam /></ErrorBoundary>);
    expect(screen.queryByText(/written to the server's log/)).toBeNull();
    expect(screen.getByRole("button", { name: "Reload" })).toBeInTheDocument();
    quiet.mockRestore();
  });
});
