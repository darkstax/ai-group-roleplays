import { authWithSshKey } from "../authClient.js";
import type { AppConfig } from "../config.js";
import { rollbackFrontend } from "../deployClient.js";
import { log } from "../logger.js";


export async function rollbackDeployment(config: AppConfig): Promise<void> {
  const token = await authWithSshKey(
    config.server,
    config.keyPath,
    config.keyPassphrase,
    config.token,
  );
  const result = await rollbackFrontend(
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
    log("rollback", `ok (${result.file_count} files, ${result.total_size_mb} MB)`);
  }
}
