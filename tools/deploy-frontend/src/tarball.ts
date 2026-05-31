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
    throw new Error(
      `Dist directory is missing index.html: ${indexFile}`
    );
  }
}
