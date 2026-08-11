import { describe, it, expect, afterEach } from "vitest";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { ensureDistOrThrow, frontendReleaseId } from "../src/tarball.js";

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

  it("matches the backend release fingerprint regardless of input file order", () => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-test-"));
    fs.mkdirSync(path.join(tmpDir, "dir"));
    fs.writeFileSync(path.join(tmpDir, "dir", "b.bin"), Buffer.from([0, 255]));
    fs.writeFileSync(path.join(tmpDir, "a.txt"), "A");

    const expected = "sha256:3c9e00eee57c43dbb603eed3a4a36f62f759db7f6e288fd24db05dd68333cb63";
    expect(frontendReleaseId(tmpDir, ["dir/b.bin", "a.txt"])).toBe(expected);
    expect(frontendReleaseId(tmpDir, ["a.txt", "dir/b.bin"])).toBe(expected);
  });
});
