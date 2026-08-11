import fs from "node:fs";
import path from "node:path";
import { createHash } from "node:crypto";

/**
 * Validates that the given dist directory exists and contains index.html.
 *
 * Throws if:
 *   - the directory does not exist, or
 *   - dist/index.html is missing.
 */
export function ensureDistOrThrow(distDir: string): void {
  if (!fs.existsSync(distDir)) {
    throw new Error(`Dist directory does not exist: ${distDir}`);
  }

  const indexFile = path.join(distDir, "index.html");
  if (!fs.existsSync(indexFile)) {
    throw new Error(`dist/index.html not found: ${indexFile}`);
  }
}

/**
 * Collect all files in a directory recursively, returning relative paths.
 */
export function collectFiles(dir: string): string[] {
  const result: string[] = [];
  const walk = (current: string) => {
    const entries = fs.readdirSync(current, { withFileTypes: true });
    for (const e of entries) {
      const full = path.join(current, e.name);
      if (e.isFile()) {
        result.push(path.relative(dir, full));
      } else if (e.isDirectory()) {
        walk(full);
      }
    }
  };
  walk(dir);
  return result;
}

/**
 * Compute total size in bytes of all files in the given directory.
 */
export function totalSize(dir: string): number {
  let size = 0;
  const walk = (current: string) => {
    const entries = fs.readdirSync(current, { withFileTypes: true });
    for (const e of entries) {
      const full = path.join(current, e.name);
      if (e.isFile()) {
        size += fs.statSync(full).size;
      } else if (e.isDirectory()) {
        walk(full);
      }
    }
  };
  walk(dir);
  return size;
}

/**
 * Compute the deterministic release identifier used by the deploy API.
 * Paths are normalized to POSIX separators and sorted by UTF-8 bytes so the
 * same dist tree hashes identically on Windows and Linux.
 */
export function frontendReleaseId(dir: string, files = collectFiles(dir)): string {
  const entries = files.map((relativePath) => {
    const normalized = relativePath.split(path.sep).join("/");
    return {
      normalized,
      pathBytes: Buffer.from(normalized, "utf8"),
      absolutePath: path.join(dir, relativePath),
    };
  });
  entries.sort((left, right) => Buffer.compare(left.pathBytes, right.pathBytes));

  const digest = createHash("sha256");
  for (const entry of entries) {
    const content = fs.readFileSync(entry.absolutePath);
    const pathLength = Buffer.alloc(4);
    pathLength.writeUInt32BE(entry.pathBytes.length);
    const fileLength = Buffer.alloc(8);
    fileLength.writeBigUInt64BE(BigInt(content.length));
    digest.update(pathLength);
    digest.update(entry.pathBytes);
    digest.update(fileLength);
    digest.update(content);
  }
  return `sha256:${digest.digest("hex")}`;
}
