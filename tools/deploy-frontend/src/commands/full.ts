// ---------------------------------------------------------------------------
// Full pipeline orchestration (Task 6)
// ---------------------------------------------------------------------------

import { ensureDistOrThrow, collectFiles } from "../tarball.js";
import { createTarGz } from "../tar.js";
import { authWithSshKey } from "../authClient.js";
import { uploadDist, getFrontendStatus } from "../deployClient.js";
import { verifyDeployment } from "../verifier.js";
import { log, error } from "../logger.js";
import type { AppConfig } from "../config.js";
import { buildFrontend } from "./build.js";

/**
 * A single step name in the full deployment pipeline.
 */
export type StepName = "build" | "auth" | "deploy" | "status" | "restart" | "verify";

/**
 * Input flags that influence which steps are included in the plan.
 */
export interface FullPlanInput {
  /** When true, omit the build step. Default: false. */
  skipBuild?: boolean;
  /** When true, append the restart step after status. Default: false. */
  restart?: boolean;
  /** When true, append the verify step after (optional) restart. Default: false. */
  verify?: boolean;
}

/**
 * The computed deployment plan.
 */
export interface FullPlan {
  /** Ordered list of step names to execute. */
  steps: StepName[];
}

/**
 * Build a deployment plan from the given input flags.
 *
 * Default steps: build → auth → deploy → status.
 *
 * Adjustments:
 * - `skipBuild: true`  → omit "build"
 * - `restart: true`    → append "restart" after status
 * - `verify: true`     → append "verify" after (optional) restart
 */
export function buildFullPlan(input: FullPlanInput): FullPlan {
  const steps: StepName[] = [];

  if (!input.skipBuild) {
    steps.push("build");
  }

  steps.push("auth", "deploy", "status");

  if (input.restart) {
    steps.push("restart");
  }

  if (input.verify) {
    steps.push("verify");
  }

  return { steps };
}

// ---------------------------------------------------------------------------
// Runtime execution
// ---------------------------------------------------------------------------

/**
 * Execute the full deployment pipeline against a real server.
 *
 * Steps:
 *   1. Build  — npm run build (unless --skip-build)
 *   2. Auth   — SSH challenge-response → elevated JWT
 *   3. Deploy — tar.gz + PUT upload
 *   4. Status — GET status and print summary
 *   5. Verify — (optional) HTTP health check
 */
export async function runFullPipeline(config: AppConfig): Promise<void> {
  // 1. Build
  if (!config.skipBuild) {
    await buildFrontend(config.distDir);
  } else {
    log("build", "skipped");
  }

  // 2. Ensure dist exists
  ensureDistOrThrow(config.distDir);

  // 3. Auth
  const token = await authWithSshKey(
    config.server,
    config.keyPath,
    config.keyPassphrase,
    config.token,
  );

  // 4. Deploy
  const files = collectFiles(config.distDir);
  log("pack", `${files.length} files → tar.gz`);
  const tarData = await createTarGz(config.distDir, files);
  await uploadDist(config.server, tarData, token);

  // 5. Status
  const status = await getFrontendStatus(config.server, token);
  printStatusSummary(status, config);

  // 6. Restart (optional)
  if (config.restart) {
    const { restartContainer } = await import("../restartRunner.js");
    await restartContainer(config);
  }

  // 7. Verify (optional)
  if (config.verify) {
    const ok = await verifyDeployment(config.verifyUrl, config.expectStatus);
    if (!ok) {
      error("verify", "deployment verification FAILED");
      process.exitCode = 1;
    }
  }

  log("done", "frontend deployed");
}

// ---------------------------------------------------------------------------
// Output helpers
// ---------------------------------------------------------------------------

function printStatusSummary(
  status: { file_count: number; total_size_mb: number; last_modified: string | null; files?: string[] },
  config: AppConfig,
): void {
  if (config.json) {
    console.log(
      JSON.stringify({
        file_count: status.file_count,
        total_size_mb: status.total_size_mb,
        last_modified: status.last_modified,
        has_index: status.files?.includes("index.html") ?? false,
      }),
    );
    return;
  }

  log(
    "status",
    `file_count=${status.file_count}, ` +
      `size=${status.total_size_mb.toFixed(2)} MB, ` +
      `modified=${status.last_modified ?? "unknown"}`,
  );
}
