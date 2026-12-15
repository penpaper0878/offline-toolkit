/** A project's files (PLAT-012): sizes in words, and the checks made before an upload is sent. */
import type { FileListing } from "../api/types";

const KB = 1024;
const MB = KB * 1024;

/** 532 bytes, 14 KB, 2.4 MB: binary units, as the server's limit is counted. */
export function fmtBytes(n: number): string {
  if (n < KB) return `${n} byte${n === 1 ? "" : "s"}`;
  const [value, unit] = n < MB ? [n / KB, "KB"] : n < 1024 * MB ? [n / MB, "MB"] : [n / (1024 * MB), "GB"];
  return `${value < 10 ? value.toFixed(1).replace(/\.0$/, "") : Math.round(value)} ${unit}`;
}

/** The line under the list: how many files, how much, and the limit for one. */
export function filesSummary(list: FileListing): string {
  const n = list.items.length;
  const what = n === 0 ? "No files" : `${n} file${n === 1 ? "" : "s"}, ${fmtBytes(list.total_size)}`;
  return `${what}. Up to ${fmtBytes(list.max_size)} a file.`;
}

/** Files that would be refused, with the reason, so they are not sent at all. */
export function refusals(files: readonly File[], maxSize: number): string[] {
  return files.flatMap((f) => f.size === 0 ? [`${f.name} is empty.`]
    : f.size > maxSize ? [`${f.name} is ${fmtBytes(f.size)}; the limit is ${fmtBytes(maxSize)}.`] : []);
}

export function uploadPath(projectId: string, name: string, description = ""): string {
  const q = new URLSearchParams({ name });
  if (description.trim()) q.set("description", description.trim());
  return `/projects/${projectId}/files?${q}`;
}
