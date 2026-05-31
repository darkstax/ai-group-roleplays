import { spawn } from "node:child_process";
import { log, error } from "./logger.js";

/**
 * Determines whether a local frontend build should be executed.
 *
 * Returns true when the build step should run (i.e. skipBuild is false),
 * and false when the caller has requested the build step be skipped.
 */
export function shouldRunBuild(skipBuild: boolean): boolean {
  return !skipBuild;
}

/**
 * Run "npm run build" in the frontend directory.
 * Resolves on success, rejects on non-zero exit.
 */
export function runBuild(frontendDir: string): Promise<void> {
  return new Promise((resolve, reject) => {
    log("build", `npm run build (in ${frontendDir})`);

    const npm = process.platform === "win32" ? "npm.cmd" : "npm";
    const child = spawn(npm, ["run", "build"], {
      cwd: frontendDir,
      stdio: ["ignore", "pipe", "pipe"],
      shell: true,
    });

    let stderr = "";

    child.stdout?.on("data", (_d: Buffer) => {
      // npm output is noisy, only capture stderr for errors
    });
    child.stderr?.on("data", (d: Buffer) => (stderr += d.toString()));

    child.on("close", (code) => {
      if (code === 0) {
        log("build", "ok");
        resolve();
      } else {
        error("build", `failed (exit ${code})\n${stderr.slice(-500)}`);
        reject(new Error(`npm run build failed with exit code ${code}`));
      }
    });

    child.on("error", (err) => {
      error("build", `failed to start npm: ${err.message}`);
      reject(err);
    });
  });
}
