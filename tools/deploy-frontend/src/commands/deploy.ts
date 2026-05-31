import { ensureDistOrThrow, collectFiles } from "../tarball.js";
import { authWithSshKey } from "../authClient.js";
import { uploadDist } from "../deployClient.js";
import { log } from "../logger.js";
import type { AppConfig } from "../config.js";
import { createTarGz } from "../tar.js";

/** Run the "deploy" sub-command: auth → tar.gz → upload */
export async function deployFrontend(config: AppConfig): Promise<void> {
  ensureDistOrThrow(config.distDir);

  const token = await authWithSshKey(
    config.server,
    config.keyPath,
    config.keyPassphrase,
    config.token,
  );

  const files = collectFiles(config.distDir);
  log("pack", `${files.length} files → tar.gz`);

  const tarData = await createTarGz(config.distDir, files);
  await uploadDist(config.server, tarData, token);
}
