import { getFrontendStatus } from "../deployClient.js";
import { authWithSshKey } from "../authClient.js";
import { log } from "../logger.js";
import type { AppConfig } from "../config.js";

/** Run the "status" sub-command: show deployed frontend state */
export async function showStatus(config: AppConfig): Promise<void> {
  const token = await authWithSshKey(
    config.server,
    config.keyPath,
    config.keyPassphrase,
    config.token,
  );

  const result = await getFrontendStatus(
    config.server,
    token,
    config.apiPrefix,
    {
      attempts: config.busyAttempts,
      intervalMs: config.busyIntervalMs,
    },
  );

  if (config.json) {
    console.log(JSON.stringify(result, null, 2));
  } else {
    console.log("Frontend Status:");
    console.log(`  Files:     ${result.file_count}`);
    console.log(`  Size:      ${result.total_size_mb.toFixed(2)} MB`);
    console.log(`  Modified:  ${result.last_modified ?? "unknown"}`);
    console.log(`  Release:   ${result.release_id ?? "unknown"}`);
    const hasIndex = result.files?.includes("index.html");
    console.log(`  index.html: ${hasIndex ? "yes" : "NO — DEPLOYMENT MAY BE BROKEN"}`);
    console.log(`  Rollback:   ${result.rollback_available ? "available" : "not available"}`);
  }
}
