import { describe, it, expect, afterEach } from "vitest";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { ensureDistOrThrow } from "../src/tarball.js";

describe("ensureDistOrThrow", () => {
  let tmpDir: string;

  afterEach(() => {
    if (tmpDir && fs.existsSync(tmpDir)) {
      fs.rmSync(tmpDir, { recursive: true, force: true });
    }
  });

  it("throws when dist directory does not exist", () => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-test-"));
    const missing = path.join(tmpDir, "nonexistent");
    expect(() => ensureDistOrThrow(missing)).toThrow();
  });

  it("throws when dist/index.html is missing", () => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-test-"));
    // dist exists but index.html does not
    expect(() => ensureDistOrThrow(tmpDir)).toThrow(/index\.html/);
  });

  it("does not throw when dist/index.html exists", () => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-test-"));
    fs.writeFileSync(path.join(tmpDir, "index.html"), "<html></html>");
    expect(() => ensureDistOrThrow(tmpDir)).not.toThrow();
  });
});
