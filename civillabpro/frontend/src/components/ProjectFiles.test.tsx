import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { dispositionName } from "../api/client";
import type { FileListing, Me, StoredFile } from "../api/types";
import { filesSummary, fmtBytes, refusals, uploadPath } from "../lib/files";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";
import { ProjectFiles } from "./ProjectFiles";

const MB = 1024 * 1024;
const file = (id: string, name: string, size: number, description = ""): StoredFile => ({
  id, project_id: "p1", name, description, media_type: "application/pdf", size, sha256: "0".repeat(64), uploaded_by_name: "Asha Kulkarni",
  created_at: "2026-12-01T10:00:00Z", updated_at: "2026-12-01T10:00:00Z",
});
const LIST: FileListing = { items: [file("f1", "Soil report.pdf", 2.4 * MB, "Bore holes BH1 to BH4"), file("f2", "GA drawing.dwg", 532)], total_size: 2.4 * MB + 532,
  max_size: 25 * MB };

function signIn(permissions: string[]) {
  useAuth.setState({ me: { permissions } as unknown as Me });
}

function setup(list: FileListing = LIST) {
  const qc = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity, retry: false } } });
  qc.setQueryData(["files", "p1"], list);
  render(<QueryClientProvider client={qc}><ProjectFiles projectId="p1" /></QueryClientProvider>);
}

afterEach(() => {
  vi.unstubAllGlobals();
  useAuth.setState({ me: null });
  useUi.setState({ toast: null });
});

describe("file sizes and checks", () => {
  it("puts sizes in binary units, as the limit is counted", () => {
    expect([fmtBytes(1), fmtBytes(532), fmtBytes(14 * 1024), fmtBytes(2.4 * MB), fmtBytes(25 * MB), fmtBytes(1536 * MB)])
      .toEqual(["1 byte", "532 bytes", "14 KB", "2.4 MB", "25 MB", "1.5 GB"]);
    expect(filesSummary(LIST)).toBe("2 files, 2.4 MB. Up to 25 MB a file.");
    expect(filesSummary({ items: [], total_size: 0, max_size: 25 * MB })).toBe("No files. Up to 25 MB a file.");
  });

  it("refuses empty and oversized files before sending them", () => {
    const chosen = [new File([], "blank.pdf"), new File(["x".repeat(11)], "big.pdf"), new File(["x".repeat(10)], "ok.pdf")];
    expect(refusals(chosen, 10)).toEqual(["blank.pdf is empty.", "big.pdf is 11 bytes; the limit is 10 bytes."]);
    expect(uploadPath("p1", "Soil report & logs.pdf", "  BH1 ")).toBe("/projects/p1/files?name=Soil+report+%26+logs.pdf&description=BH1");
  });

  it("reads the UTF-8 name of a download before the plain one", () => {
    expect(dispositionName("attachment; filename=\"_____ _A_.pdf\"; filename*=UTF-8''%E0%A4%A8%E0%A4%95%E0%A5%8D%E0%A4%B6%E0%A4%BE%20%22A%22.pdf"))
      .toBe("नक्शा \"A\".pdf");
    expect(dispositionName("attachment; filename=\"report.pdf\"")).toBe("report.pdf");
    expect(dispositionName("attachment; filename=\"x.pdf\"; filename*=UTF-8''%E0%A4")).toBe("x.pdf");
    expect(dispositionName(null)).toBeUndefined();
  });
});

describe("files panel", () => {
  it("lists the files with their sizes, and offers changes to those who may make them", () => {
    signIn(["project:read", "file:write"]);
    setup();
    const rows = within(screen.getByRole("table")).getAllByRole("row").slice(1);
    expect(rows.map((r) => r.textContent)).toEqual([
      expect.stringMatching(/^Soil report\.pdfBore holes BH1 to BH42\.4 MBAsha Kulkarni/),
      expect.stringMatching(/^GA drawing\.dwg532 bytesAsha Kulkarni/),
    ]);
    expect(screen.getByText("2 files, 2.4 MB. Up to 25 MB a file.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add files" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Edit Soil report.pdf" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Delete GA drawing.dwg" })).toBeInTheDocument();
  });

  it("lets a reader download but not change", () => {
    signIn(["project:read"]);
    setup();
    expect(screen.getByRole("button", { name: "Download Soil report.pdf" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add files" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Delete / })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Edit / })).toBeNull();
  });

  it("says what files are for when there are none", () => {
    signIn(["project:read", "file:write"]);
    setup({ items: [], total_size: 0, max_size: 25 * MB });
    expect(screen.getByText("No files in this project yet")).toBeInTheDocument();
    expect(screen.getByText(/add them here or drop them on this card\. Up to 25 MB a file\./)).toBeInTheDocument();
  });

  it("sends each file as the body of its own request and reports the ones not sent", async () => {
    signIn(["project:read", "file:write"]);
    const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
    const added = file("f3", "Site photo.jpg", 3);
    const fetch = vi.fn(async (_url: string, init?: RequestInit) => init?.method === "POST" ? json(added, 201)
      : json({ ...LIST, items: [added, ...LIST.items], total_size: LIST.total_size + 3 }));
    vi.stubGlobal("fetch", fetch);
    setup();
    const photo = new File(["jpg"], "Site photo.jpg", { type: "image/jpeg" });
    fireEvent.change(screen.getByLabelText("Files to add"), { target: { files: [new File([], "blank.pdf"), photo] } });
    await waitFor(() => expect(useUi.getState().toast?.message).toBe("1 added. Not added: blank.pdf is empty."));
    const posts = fetch.mock.calls.filter(([, init]) => init?.method === "POST");
    expect(posts).toHaveLength(1);
    const [url, init] = posts[0] as [string, RequestInit];
    expect(url).toMatch(/\/api\/v1\/projects\/p1\/files\?name=Site\+photo\.jpg$/);
    expect(init.method).toBe("POST");
    expect(init.body).toBe(photo);
    expect((init.headers as Record<string, string>)["Content-Type"]).toBe("image/jpeg");
    expect(await screen.findByText("3 files, 2.4 MB. Up to 25 MB a file.")).toBeInTheDocument(); // the list is read again
  });
});
