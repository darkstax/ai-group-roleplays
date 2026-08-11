import { afterEach, describe, expect, it } from "vitest";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import zlib from "node:zlib";
import { createTarGz } from "../src/tar.js";

function readHeaderPath(tarGz: Buffer): string {
  const header = zlib.gunzipSync(tarGz).subarray(0, 512);
  const readField = (start: number, length: number) =>
    header.subarray(start, start + length).toString("utf8").replace(/\0.*$/, "");
  const name = readField(0, 100);
  const prefix = readField(345, 155);
  return prefix ? `${prefix}/${name}` : name;
}

describe("createTarGz", () => {
  let tempDir = "";

  afterEach(() => {
    if (tempDir) fs.rmSync(tempDir, { recursive: true, force: true });
  });

  it("preserves nested paths longer than 100 bytes with a ustar prefix", async () => {
    tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-tar-"));
    const relative = path.join(
      "assets",
      "nested-directory-segment".repeat(4),
      "application-bundle.js",
    );
    fs.mkdirSync(path.dirname(path.join(tempDir, relative)), { recursive: true });
    fs.writeFileSync(path.join(tempDir, relative), "console.log('ok')");

    const archive = await createTarGz(tempDir, [relative]);

    expect(readHeaderPath(archive)).toBe(relative.replace(/\\/g, "/"));
  });

  it("rejects paths that cannot be represented without truncation", async () => {
    tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-tar-"));
    const relative = `${"x".repeat(101)}.js`;
    fs.writeFileSync(path.join(tempDir, relative), "content");

    await expect(createTarGz(tempDir, [relative])).rejects.toThrow(
      /cannot be represented safely/,
    );
  });
});
