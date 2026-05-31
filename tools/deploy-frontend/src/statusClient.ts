// ---------------------------------------------------------------------------
// Status client contract (Task 5)
//
// Pure module — no network calls.  Defines the shape of a frontend status
// response returned by the deploy server and provides a helper to derive a
// human- / machine-readable summary from it.
// ---------------------------------------------------------------------------

/**
 * Raw shape returned by the server's `/api/frontend/status` endpoint (or
 * equivalent).  Fields intentionally mirror the JSON the server emits.
 */
export interface FrontendStatusResponse {
  /** Server-reported status string (e.g. "ok", "error"). */
  status: string;
  /** List of files currently deployed.  May be omitted or undefined. */
  files?: string[];
  /** Server-reported file count (informational; we prefer files.length). */
  file_count: number;
  /** ISO-8601 timestamp of last deploy, if available. */
  deployed_at?: string;
}

/**
 * Derived, normalized view of a status response.
 *
 * `valid` is `true` only when `index.html` is present in the file list and
 * there is at least one file deployed.
 */
export interface StatusSummary {
  /** Whether the deployed frontend is considered complete / valid. */
  valid: boolean;
  /** Whether `index.html` is present in the deployed files. */
  hasIndex: boolean;
  /** Actual file count (prefer files.length, fall back to file_count). */
  fileCount: number;
  /** The resolved file list (empty array when the server omits `files`). */
  files: string[];
  /** Original response object for downstream consumers that need raw data. */
  raw: FrontendStatusResponse;
}

/**
 * Derive a `StatusSummary` from a raw server response.
 *
 * Rules:
 * - When `files` is missing or undefined, treat it as `[]`.
 * - `fileCount` is `files.length` when the array is present; otherwise falls
 *   back to `file_count` from the response.
 * - `valid` is `true` when `index.html` is present AND `fileCount >= 1`.
 */
export function summarizeStatus(status: FrontendStatusResponse): StatusSummary {
  const files = status.files ?? [];
  const fileCount = status.files != null ? files.length : status.file_count;
  const hasIndex = files.includes("index.html");

  return {
    valid: hasIndex && fileCount >= 1,
    hasIndex,
    fileCount,
    files,
    raw: status,
  };
}
