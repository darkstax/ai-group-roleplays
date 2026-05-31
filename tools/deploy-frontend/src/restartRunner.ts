import { spawn } from "node:child_process";
import { log, error } from "./logger.js";
import type { AppConfig } from "./config.js";

/**
 * Restart the Docker container and sync frontend files.
 *
 * Connects via SSH and runs:
 *   1. docker cp host_path/. container:container_path
 *   2. docker restart container
 *
 * This is opt-in: only executed when --restart flag is set.
 */
export function restartContainer(config: AppConfig): Promise<void> {
  const container = config.container || "ai-group-chat";
  const remoteDist = config.remoteDist || "/dockerData/ai-group-chat/frontend-dist";
  const containerDist = config.remoteTarget || "/app/frontend/dist";

  const script = [
    `mkdir -p "${remoteDist}"`,
    `docker cp "${remoteDist}/." "${container}:${containerDist}" 2>/dev/null || echo "  (docker cp skipped — files already mounted)"`,
    `docker restart "${container}"`,
    `echo "  Container restarted: ${container}"`,
  ].join("\n");

  return new Promise((resolve, reject) => {
    log("restart", `syncing to container ${container}...`);

    const child = spawn("ssh", [
      "root@106.52.167.137",
      script,
    ], {
      stdio: ["ignore", "pipe", "pipe"],
      shell: false,
    });

    let stdout = "";
    let stderr = "";

    child.stdout?.on("data", (d: Buffer) => (stdout += d.toString()));
    child.stderr?.on("data", (d: Buffer) => (stderr += d.toString()));

    child.on("close", (code) => {
      if (code === 0) {
        if (stdout) console.log(stdout.trim());
        log("restart", "ok");
        resolve();
      } else {
        error("restart", `failed (exit ${code})`);
        if (stderr) error("restart", stderr.slice(-500));
        reject(new Error(`SSH restart failed with exit code ${code}`));
      }
    });

    child.on("error", (err) => {
      error("restart", `cannot run ssh: ${err.message}`);
      log(
        "restart",
        "Tip: Ensure OpenSSH client is installed and ~/.ssh/id_ed25519 exists.",
      );
      reject(err);
    });
  });
}
