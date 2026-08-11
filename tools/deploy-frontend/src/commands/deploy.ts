import { ensureDistOrThrow, collectFiles, frontendReleaseId } from "../tarball.js";
import { authWithSshKey } from "../authClient.js";
import {
  getFrontendStatus,
  rollbackFrontend,
  uploadDist,
  type StatusResult,
  type UploadResult,
} from "../deployClient.js";
import { log } from "../logger.js";
import type { AppConfig } from "../config.js";
import { createTarGz } from "../tar.js";

/** Run the "deploy" sub-command: auth → upload → active release verification. */
export async function deployFrontend(config: AppConfig): Promise<UploadResult> {
  const token = await authWithSshKey(
    config.server,
    config.keyPath,
    config.keyPassphrase,
    config.token,
  );

  const deployment = await deployPreparedFrontend(config, token);
  return deployment.upload;
}

export interface PreparedDeployResult {
  upload: UploadResult;
  status: StatusResult;
  releaseId: string;
}

export async function deployPreparedFrontend(
  config: AppConfig,
  token: string,
): Promise<PreparedDeployResult> {
  ensureDistOrThrow(config.distDir);
  const files = collectFiles(config.distDir);
  const releaseId = frontendReleaseId(config.distDir, files);
  log("pack", `${files.length} files → tar.gz`);
  log("release", releaseId);

  const tarData = await createTarGz(config.distDir, files);
  const retryOptions = {
    attempts: config.busyAttempts,
    intervalMs: config.busyIntervalMs,
  };
  const upload = await uploadDist(
    config.server,
    tarData,
    token,
    config.apiPrefix,
    retryOptions,
  );
  if (upload.release_id !== releaseId) {
    await rejectReleaseMismatch(
      config,
      token,
      upload.rollback_available,
      `Uploaded release fingerprint mismatch (expected ${releaseId}, server reported ${upload.release_id ?? "missing"})`,
    );
  }

  const status = await getFrontendStatus(
    config.server,
    token,
    config.apiPrefix,
    retryOptions,
  );
  if (status.release_id !== releaseId) {
    await rejectReleaseMismatch(
      config,
      token,
      status.rollback_available ?? upload.rollback_available,
      `Active release fingerprint mismatch (expected ${releaseId}, server reported ${status.release_id ?? "missing"})`,
    );
  }
  return { upload, status, releaseId };
}

async function rejectReleaseMismatch(
  config: AppConfig,
  token: string,
  rollbackAvailable: boolean,
  reason: string,
): Promise<never> {
  if (!rollbackAvailable) {
    throw new Error(`${reason}; no previous frontend is available for rollback`);
  }

  log("rollback", "release fingerprint mismatch; restoring the previous frontend");
  try {
    await rollbackFrontend(
      config.server,
      token,
      config.apiPrefix,
      {
        attempts: config.busyAttempts,
        intervalMs: config.busyIntervalMs,
      },
    );
  } catch (rollbackError: any) {
    throw new Error(`${reason}; automatic rollback failed: ${rollbackError.message}`);
  }
  throw new Error(`${reason}; previous frontend restored`);
}
