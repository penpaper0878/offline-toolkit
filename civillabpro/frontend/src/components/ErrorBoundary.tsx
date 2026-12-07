import Button from "@mui/material/Button";
import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
  /** Sends the error to the server's log; returns whether it did (only for a signed-in user). */
  report: (error: unknown, component: string) => boolean;
}

interface State { error: Error | null; reported: boolean }

/**
 * A screen that throws while rendering shows what failed and a way on, instead of an empty window. The shell keys one
 * of these by the screen's path, so the sidebar keeps working and moving to another screen starts afresh.
 */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null, reported: false };

  static getDerivedStateFromError(error: unknown): Partial<State> {
    return { error: error instanceof Error ? error : new Error(String(error)) };
  }

  componentDidCatch(error: unknown, info: ErrorInfo) {
    this.setState({ reported: this.props.report(error, info.componentStack ?? "") });
  }

  render() {
    const { error, reported } = this.state;
    if (!error) return this.props.children;
    return (
      <div className="p-6 max-w-[640px]" role="alert">
        <h1 className="m-0 text-lg font-semibold">This screen stopped working</h1>
        <p className="mt-2 mb-0 text-[var(--clp-bad)] break-words">{error.message || error.name}</p>
        <p className="mt-3 mb-0 text-[var(--clp-ink-2)]">
          {reported ? "The error has been written to the server's log with this screen's address. " : ""}
          What you saved is safe. Try again, or reload the page; changes on this screen that were not saved yet are lost on a reload.
        </p>
        <div className="mt-4 flex gap-2">
          <Button variant="contained" size="small" onClick={() => this.setState({ error: null, reported: false })}>Try again</Button>
          <Button variant="outlined" size="small" onClick={() => window.location.reload()}>Reload</Button>
        </div>
      </div>
    );
  }
}
