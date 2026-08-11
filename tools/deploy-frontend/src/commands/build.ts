import path from "node:path";
import { spawn } from "node:child_process";
import { log, error } from "../logger.js";

/**
 * Build the Vue frontend project.
 * Assumes the frontend directory is at ../frontend relative to this CLI package.
 */
export async function buildFrontend(distDir: string): Promise<void> {
  // Resolve frontend directory from dist path
  const frontendDir = path.resolve(distDir, "..");
  const npm = process.platform === "win32" ? "npm.cmd" : "npm";

  return new Promise((resolve, reject) => {
    log("build", "npm run build ...");
    const child = spawn(npm, ["run", "build"], {
      cwd: frontendDir,
      stdio: ["ignore", "pipe", "pipe"],
      shell: process.platform === "win32",
    });

    let stderr = "";
    child.stderr?.on("data", (d: Buffer) => (stderr += d.toString()));

    child.on("close", (code) => {
      if (code === 0) {
        log("build", "ok");
        resolve();
      } else {
        error("build", `failed (exit ${code})`);
        if (stderr) error("build", stderr.slice(-500));
        reject(new Error(`Build exited with code ${code}`));
      }
    });

    child.on("error", (err) => {
      error("build", `cannot start npm: ${err.message}`);
      reject(err);
    });
  });
}
