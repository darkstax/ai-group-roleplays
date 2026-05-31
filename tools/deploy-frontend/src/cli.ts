#!/usr/bin/env node
/**
 * deploy-frontend CLI entry point.
 *
 * When invoked with no command (or a flag as first arg), defaults to "full".
 *
 * Commands:
 *   full    – build frontend + deploy to server (default)
 *   build   – local frontend build only
 *   deploy  – deploy pre-built assets to server
 *   status  – check server connectivity / deployed version
 *   restart – restart remote services
 *   verify  – post-deploy health check
 */
import { fileURLToPath } from "node:url";
import path from "node:path";
import type { AppConfig } from "./index.js";
import {
  buildConfigFromArgs,
  setVerbose,
  buildFullPlan,
} from "./index.js";

/**
 * Core CLI logic, separated from process.argv for testability.
 *
 * 1. Parses the given args array into an AppConfig.
 * 2. Applies verbose flag to the global logger.
 * 3. In dry-run mode, prints the resolved config and planned steps.
 *
 * Returns the resolved AppConfig so tests can assert on it.
 */
export function run(args: string[]): AppConfig {
  const config = buildConfigFromArgs(args);
  setVerbose(config.verbose);

  if (config.dryRun) {
    const plan = buildFullPlan({
      skipBuild: config.skipBuild,
      restart: config.command === 'restart',
      verify: config.command === 'verify',
    });

    const output = {
      command: config.command,
      server: config.server,
      distDir: config.distDir,
      skipBuild: config.skipBuild,
      verbose: config.verbose,
      dryRun: config.dryRun,
      json: config.json,
      keyPath: config.keyPath,
      token: config.token,
      plan: plan.steps,
    };

    console.log(JSON.stringify(output, null, 2));
  }

  return config;
}

// ---------------------------------------------------------------------------
// Entry point — only executes when this file is the main module.
// ---------------------------------------------------------------------------
const __filename = fileURLToPath(import.meta.url);
const isMain =
  process.argv[1] && path.resolve(process.argv[1]) === path.resolve(__filename);

if (isMain) {
  const config = run(process.argv.slice(2));

  if (!config.dryRun) {
    console.log(`[deploy-frontend] command: ${config.command}`);
  }
}
