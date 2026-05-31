import fs from "node:fs";
import path from "node:path";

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
