#!/usr/bin/env node
/**
 * deploy-frontend CLI entry point.
 *
 * Default (no args): full pipeline (build → auth → deploy → status)
 *
 * Commands: build | deploy | status | full | restart | verify
 */
import { fileURLToPath } from "node:url";
import path from "node:path";
import { buildConfigFromArgs, setVerbose, log, error } from "./index.js";
import { runFullPipeline } from "./commands/full.js";
import { buildFrontend } from "./commands/build.js";
import { deployFrontend } from "./commands/deploy.js";
import { showStatus } from "./commands/status.js";

export function run(args: string[]): ReturnType<typeof buildConfigFromArgs> {
  const config = buildConfigFromArgs(args);
  setVerbose(config.verbose);

  if (config.dryRun) {
    // For backward compatibility, the old tests expect the plan field
    const output = {
      command: config.command,
      server: config.server,
      distDir: config.distDir,
      skipBuild: config.skipBuild,
      verbose: config.verbose,
      dryRun: config.dryRun,
      json: config.json,
      keyPath: config.keyPath,
      token: config.token || null,
      plan: config.skipBuild
        ? ["auth", "deploy", "status"]
        : ["build", "auth", "deploy", "status"],
    };
    console.log(JSON.stringify(output, null, 2));
    return config;
  }

  // Route to the appropriate command
  const cmd = config.command;
  (async () => {
    try {
      switch (cmd) {
        case "full":
          await runFullPipeline(config);
          break;
        case "build":
          await buildFrontend(config.distDir);
          break;
        case "deploy":
          await deployFrontend(config);
          break;
        case "status":
          await showStatus(config);
          break;
        case "restart": {
          const { restartContainer } = await import("./restartRunner.js");
          await restartContainer(config);
          break;
        }
        case "verify": {
          const { verifyDeployment } = await import("./verifier.js");
          const ok = await verifyDeployment(config.verifyUrl, config.expectStatus);
          process.exitCode = ok ? 0 : 1;
          break;
        }
        default:
          error("cli", `unknown command: ${cmd}`);
          process.exitCode = 1;
      }
    } catch (e: any) {
      error("cli", e.message);
      if (config.verbose) console.error(e);
      process.exitCode = 1;
    }
  })();

  return config;
}

// Entry point
const __filename = fileURLToPath(import.meta.url);
const isMain =
  process.argv[1] && path.resolve(process.argv[1]) === path.resolve(__filename);

if (isMain) {
  run(process.argv.slice(2));
}
