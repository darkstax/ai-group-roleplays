import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";

import { authWithSshKey } from "../authClient.js";
import type { AppConfig } from "../config.js";
import { getFrontendStatus, type StatusResult } from "../deployClient.js";
import { log } from "../logger.js";
import { verifyDeployment } from "../verifier.js";

export type DoctorStatus = "ok" | "warning" | "failed";

export interface DoctorCheck {
  name: "config" | "build" | "dist" | "credentials" | "auth" | "deploy-api" | "public-url";
  status: DoctorStatus;
  detail: string;
}

export interface DoctorResult {
  command: "doctor";
  ok: boolean;
  checks: DoctorCheck[];
  remoteStatus?: StatusResult;
}

/**
 * Validate the complete deployment path without uploading, rolling back, or
 * restarting anything on the target server.
 */
export async function runDoctor(config: AppConfig): Promise<DoctorResult> {
  const checks: DoctorCheck[] = [];
  addCheck(checks, "config", "ok", config.configPath
    ? `loaded ${config.configPath}`
    : "using defaults, environment variables, and command-line flags");

  inspectLocalBuild(config, checks);
  inspectCredentials(config, checks);

  let token: string | undefined;
  try {
    token = await authWithSshKey(
      config.server,
      config.keyPath,
      config.keyPassphrase,
      config.token,
    );
    addCheck(checks, "auth", "ok", "elevated authentication succeeded");
  } catch (error: any) {
    addCheck(checks, "auth", "failed", error.message);
  }

  let remoteStatus: StatusResult | undefined;
  if (token) {
    try {
      remoteStatus = await getFrontendStatus(
        config.server,
        token,
        config.apiPrefix,
        {
          attempts: config.busyAttempts,
          intervalMs: config.busyIntervalMs,
        },
      );
      addCheck(
        checks,
        "deploy-api",
        "ok",
        `${remoteStatus.file_count} active files, release ${remoteStatus.release_id ?? "not deployed"}`,
      );
    } catch (error: any) {
      addCheck(checks, "deploy-api", "failed", error.message);
    }
  } else {
    addCheck(checks, "deploy-api", "failed", "skipped because authentication failed");
  }

  const publicHealthy = await verifyDeployment(config.verifyUrl, config.expectStatus, {
    attempts: config.verifyAttempts,
    intervalMs: config.verifyIntervalMs,
  });
  addCheck(
    checks,
    "public-url",
    publicHealthy ? "ok" : "failed",
    publicHealthy
      ? `${config.verifyUrl} returned HTTP ${config.expectStatus}`
      : `${config.verifyUrl} did not return HTTP ${config.expectStatus}`,
  );

  return {
    command: "doctor",
    ok: checks.every((check) => check.status !== "failed"),
    checks,
    remoteStatus,
  };
}

function inspectLocalBuild(config: AppConfig, checks: DoctorCheck[]): void {
  const frontendDir = path.dirname(config.distDir);
  const packagePath = path.join(frontendDir, "package.json");

  if (!config.skipBuild) {
    if (!fs.existsSync(packagePath)) {
      addCheck(checks, "build", "failed", `package.json not found: ${packagePath}`);
    } else {
      try {
        const pkg = JSON.parse(fs.readFileSync(packagePath, "utf8"));
        if (typeof pkg?.scripts?.build !== "string" || !pkg.scripts.build.trim()) {
          addCheck(checks, "build", "failed", `build script not found in ${packagePath}`);
        } else {
          const npm = process.platform === "win32" ? "npm.cmd" : "npm";
          const result = spawnSync(npm, ["--version"], {
            encoding: "utf8",
            shell: process.platform === "win32",
          });
          if (result.status === 0) {
            addCheck(checks, "build", "ok", `npm ${result.stdout.trim()} and frontend build script found`);
          } else {
            addCheck(checks, "build", "failed", result.error?.message ?? "npm is unavailable");
          }
        }
      } catch (error: any) {
        addCheck(checks, "build", "failed", `cannot inspect ${packagePath}: ${error.message}`);
      }
    }
  } else {
    addCheck(checks, "build", "warning", "build is disabled by --skip-build");
  }

  const indexPath = path.join(config.distDir, "index.html");
  if (fs.existsSync(indexPath)) {
    addCheck(checks, "dist", "ok", `existing build found at ${indexPath}`);
  } else if (config.skipBuild) {
    addCheck(checks, "dist", "failed", `--skip-build requires ${indexPath}`);
  } else {
    addCheck(checks, "dist", "warning", `${indexPath} will be created by the build step`);
  }
}

function inspectCredentials(config: AppConfig, checks: DoctorCheck[]): void {
  if (config.token) {
    addCheck(checks, "credentials", "ok", "using an in-memory or token-file credential");
    return;
  }

  const missing = [config.keyPath, `${config.keyPath}.pub`].filter((file) => !fs.existsSync(file));
  if (missing.length) {
    addCheck(checks, "credentials", "failed", `missing SSH key file(s): ${missing.join(", ")}`);
  } else {
    addCheck(checks, "credentials", "ok", `SSH key pair found at ${config.keyPath}`);
  }
}

function addCheck(
  checks: DoctorCheck[],
  name: DoctorCheck["name"],
  status: DoctorStatus,
  detail: string,
): void {
  checks.push({ name, status, detail });
  log(`doctor:${name}`, `${status}: ${detail}`);
}
