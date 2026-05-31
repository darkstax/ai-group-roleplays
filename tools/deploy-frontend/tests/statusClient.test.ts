import { describe, it, expect } from "vitest";
import type { FrontendStatusResponse, StatusSummary } from "../src/statusClient.js";
import { summarizeStatus } from "../src/statusClient.js";

// ---------------------------------------------------------------------------
// Type shape checks (compile-time only; runtime assertions below)
// ---------------------------------------------------------------------------

describe("summarizeStatus", () => {
  // ---- valid deployment scenarios ----

  it("returns valid=true with correct counts for a standard response", () => {
    const response: FrontendStatusResponse = {
      status: "ok",
      files: ["index.html", "assets/app.js", "assets/style.css"],
      file_count: 3,
    };
    const summary = summarizeStatus(response);
    expect(summary.valid).toBe(true);
    expect(summary.fileCount).toBe(3);
    expect(summary.hasIndex).toBe(true);
    expect(summary.files).toEqual(["index.html", "assets/app.js", "assets/style.css"]);
    expect(summary.raw).toBe(response);
  });

  it("returns valid=true when index.html is present among many files", () => {
    const files = ["index.html", "a.js", "b.js", "c.js", "d.js", "e.js"];
    const response: FrontendStatusResponse = {
      status: "ok",
      files,
      file_count: 6,
    };
    const summary = summarizeStatus(response);
    expect(summary.valid).toBe(true);
    expect(summary.fileCount).toBe(6);
    expect(summary.hasIndex).toBe(true);
  });

  // ---- invalid deployment scenarios ----

  it("returns valid=false when index.html is missing from files", () => {
    const response: FrontendStatusResponse = {
      status: "ok",
      files: ["assets/app.js", "assets/style.css"],
      file_count: 2,
    };
    const summary = summarizeStatus(response);
    expect(summary.valid).toBe(false);
    expect(summary.hasIndex).toBe(false);
    expect(summary.fileCount).toBe(2);
  });

  it("returns valid=false when files array is empty", () => {
    const response: FrontendStatusResponse = {
      status: "ok",
      files: [],
      file_count: 0,
    };
    const summary = summarizeStatus(response);
    expect(summary.valid).toBe(false);
    expect(summary.hasIndex).toBe(false);
    expect(summary.fileCount).toBe(0);
  });

  // ---- missing/undefined files field ----

  it("treats missing files as empty array", () => {
    const response: FrontendStatusResponse = {
      status: "ok",
      file_count: 0,
    };
    const summary = summarizeStatus(response);
    expect(summary.valid).toBe(false);
    expect(summary.files).toEqual([]);
    expect(summary.fileCount).toBe(0);
    expect(summary.hasIndex).toBe(false);
  });

  it("treats undefined files as empty array", () => {
    const response: FrontendStatusResponse = {
      status: "error",
      files: undefined,
      file_count: 0,
    };
    const summary = summarizeStatus(response);
    expect(summary.files).toEqual([]);
    expect(summary.fileCount).toBe(0);
  });

  // ---- boundary / edge cases ----

  it("returns valid=true when only file is index.html (file_count=1)", () => {
    const response: FrontendStatusResponse = {
      status: "ok",
      files: ["index.html"],
      file_count: 1,
    };
    const summary = summarizeStatus(response);
    expect(summary.valid).toBe(true);
    expect(summary.hasIndex).toBe(true);
    expect(summary.fileCount).toBe(1);
  });

  it("uses files.length for fileCount when files array is present", () => {
    const response: FrontendStatusResponse = {
      status: "ok",
      files: ["index.html", "main.js"],
      file_count: 999, // deliberately inconsistent
    };
    const summary = summarizeStatus(response);
    expect(summary.fileCount).toBe(2);
  });

  it("uses files.length=0 for fileCount when files is explicitly empty", () => {
    const response: FrontendStatusResponse = {
      status: "ok",
      files: [],
      file_count: 999, // stale server count
    };
    const summary = summarizeStatus(response);
    expect(summary.fileCount).toBe(0);
    expect(summary.valid).toBe(false);
  });

  it("falls back to file_count when files field is absent", () => {
    const response: FrontendStatusResponse = {
      status: "ok",
      file_count: 5,
    };
    const summary = summarizeStatus(response);
    expect(summary.fileCount).toBe(5);
  });

  it("preserves the original response as raw", () => {
    const response: FrontendStatusResponse = {
      status: "ok",
      files: ["index.html"],
      file_count: 1,
      deployed_at: "2026-05-31T00:00:00Z",
    };
    const summary = summarizeStatus(response);
    expect(summary.raw).toBe(response);
    expect(summary.raw.deployed_at).toBe("2026-05-31T00:00:00Z");
  });
});
