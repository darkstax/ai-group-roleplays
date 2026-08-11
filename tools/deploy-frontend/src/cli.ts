#!/usr/bin/env node
/**
 * deploy-frontend CLI entry point.
 *
 * Default (no args): full pipeline (build → auth → deploy → status)
 *
 * Commands: build | deploy | status | full | rollback | doctor | restart | verify
 */
import { fileURLToPath } from "node:url";
import path from "node:path";
import { buildConfigFromArgs, setQuiet, setVerbose, error } from "./index.js";
import { runFullPipeline } from "./commands/full.js";
import { buildFrontend } from "./commands/build.js";
import { deployFrontend } from "./commands/deploy.js";
import { showStatus } from "./commands/status.js";
import { rollbackDeployment } from "./commands/rollback.js";

const HELP = `deploy-frontend [command] [options]

Commands:
  full       Build, authenticate, upload, and verify server status (default)
  build      Build the local Vue frontend
  deploy     Upload an existing dist directory
  status     Show deployed frontend status
  rollback   Swap the active frontend with the previous deployment
  doctor     Check local build, credentials, deploy API, and public URL
  verify     Check the public URL
  restart    Explicitly restart the configured container over SSH

Options:
  --server <url>       Target server (or DEPLOY_FRONTEND_SERVER)
  --config <path>      Load deployment defaults from a JSON file
  --no-config          Ignore env/project deployment config files
  --api-prefix <path>  Deploy API prefix (default /api/admin/frontend)
  --dist <path>        Frontend dist directory (default ./frontend/dist)
  --skip-build         Skip npm run build in the full command
  --key <path>         SSH private key used for elevated authentication
  --token <jwt>        Use an existing elevated admin JWT (visible in argv)
  --token-file <path>  Read an elevated JWT from a file
  --verify             Verify the public URL after deployment
  --no-verify          Disable verification enabled by the config file
  --verify-url <url>   Public URL to verify (default server root)
  --expect-status <n>  Expected verification status (default 200)
  --verify-attempts N  Verification attempts (default 5, max 20)
  --verify-interval-ms Delay between attempts (default 1000)
  --busy-attempts N    Retryable deployment-busy attempts (default 5, max 20)
  --busy-interval-ms N Fallback busy retry delay (default 1000)
  --no-rollback-on-verify-failure
                       Keep a failed deployment for investigation
  --rollback-on-verify-failure
                       Re-enable automatic rollback from the command line
  --json               Emit machine-readable output
  --dry-run            Print the resolved plan without executing it
  -h, --help           Show this help

Environment:
  DEPLOY_FRONTEND_TOKEN  Elevated JWT without exposing it in process arguments
  DEPLOY_FRONTEND_CONFIG Deployment config path
  DEPLOY_FRONTEND_SERVER Target server override
  SSH_KEY_PASSPHRASE    Passphrase for the configured SSH private key
`;

export async function run(args: string[]): Promise<ReturnType<typeof buildConfigFromArgs>> {
  const config = buildConfigFromArgs(args);
  setVerbose(config.verbose);
  setQuiet(config.json);

  if (config.help) {
    console.log(HELP);
    return config;
  }

  if (config.dryRun) {
    // For backward compatibility, the old tests expect the plan field
    const output = {
      command: config.command,
      server: config.server,
      apiPrefix: config.apiPrefix,
      configPath: config.configPath ?? null,
      distDir: config.distDir,
      skipBuild: config.skipBuild,
      verbose: config.verbose,
      dryRun: config.dryRun,
      json: config.json,
      keyPath: config.keyPath,
      tokenProvided: Boolean(config.token),
      verify: config.verify,
      verifyUrl: config.verifyUrl,
      expectStatus: config.expectStatus,
      verifyAttempts: config.verifyAttempts,
      verifyIntervalMs: config.verifyIntervalMs,
      rollbackOnVerifyFailure: config.rollbackOnVerifyFailure,
      busyAttempts: config.busyAttempts,
      busyIntervalMs: config.busyIntervalMs,
      plan: dryRunPlan(config),
    };
    console.log(JSON.stringify(output, null, 2));
    return config;
  }

  try {
    switch (config.command) {
        case "full":
          await runFullPipeline(config);
          break;
        case "build":
          await buildFrontend(config.distDir);
          if (config.json) {
            console.log(JSON.stringify({ command: "build", status: "ok" }));
          }
          break;
        case "deploy": {
          const result = await deployFrontend(config);
          if (config.json) console.log(JSON.stringify(result));
          break;
        }
        case "status":
          await showStatus(config);
          break;
        case "rollback":
          await rollbackDeployment(config);
          break;
        case "doctor": {
          const { runDoctor } = await import("./commands/doctor.js");
          const result = await runDoctor(config);
          if (config.json) console.log(JSON.stringify(result, null, 2));
          process.exitCode = result.ok ? 0 : 1;
          break;
        }
        case "restart": {
          const { restartContainer } = await import("./restartRunner.js");
          await restartContainer(config);
          if (config.json) {
            console.log(JSON.stringify({ command: "restart", status: "ok" }));
          }
          break;
        }
        case "verify": {
          const { verifyDeployment } = await import("./verifier.js");
          const ok = await verifyDeployment(config.verifyUrl, config.expectStatus, {
            attempts: config.verifyAttempts,
            intervalMs: config.verifyIntervalMs,
          });
          if (config.json) {
            console.log(
              JSON.stringify({ command: "verify", status: ok ? "ok" : "failed" }),
            );
          }
          process.exitCode = ok ? 0 : 1;
          break;
        }
      default:
        error("cli", `unknown command: ${config.command}`);
        process.exitCode = 1;
    }
  } catch (e: any) {
    error("cli", e.message);
    if (config.verbose) console.error(e);
    process.exitCode = 1;
  }

  return config;
}

function dryRunPlan(config: ReturnType<typeof buildConfigFromArgs>): string[] {
  if (config.command === "full") {
    const plan = config.skipBuild
      ? ["auth", "deploy", "status"]
      : ["build", "auth", "deploy", "status"];
    if (config.restart) plan.push("restart");
    if (config.verify) plan.push("verify");
    return plan;
  }
  if (["deploy", "status", "rollback"].includes(config.command)) {
    return ["auth", config.command];
  }
  if (config.command === "doctor") {
    return ["local", "auth", "status", "verify"];
  }
  return [config.command];
}

// Entry point
const __filename = fileURLToPath(import.meta.url);
const isMain =
  process.argv[1] && path.resolve(process.argv[1]) === path.resolve(__filename);

if (isMain) {
  void run(process.argv.slice(2)).catch((e: any) => {
    error("cli", e.message);
    process.exitCode = 1;
  });
}
