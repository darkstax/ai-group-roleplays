import path from "node:path";
import { existsSync, readFileSync } from "node:fs";

// ---------------------------------------------------------------------------
// Command resolution (Task 1)
// ---------------------------------------------------------------------------

export type CommandName = 'full' | 'build' | 'deploy' | 'status' | 'rollback' | 'doctor' | 'restart' | 'verify'

export function resolveDefaultCommand(input: string | undefined): CommandName {
  if (!input) return 'full'
  const allowed: CommandName[] = ['full', 'build', 'deploy', 'status', 'rollback', 'doctor', 'restart', 'verify']
  if (!allowed.includes(input as CommandName)) {
    throw new Error(`Unknown command: ${input}`)
  }
  return input as CommandName
}

// ---------------------------------------------------------------------------
// Application config (Task 2)
// ---------------------------------------------------------------------------

export interface AppConfig {
  /** Resolved command name. Default: 'full' */
  command: CommandName;
  /** Target server URL. Default: https://chat.example.com */
  server: string;
  /** API prefix for the dedicated frontend deploy API. */
  apiPrefix: string;
  /** Resolved absolute path to the frontend dist directory. */
  distDir: string;
  /** When true, skip the local frontend build step. */
  skipBuild: boolean;
  /** Enable debug-level logging. */
  verbose: boolean;
  /** Print what would be done without executing. */
  dryRun: boolean;
  /** When true, emit machine-readable JSON output instead of human text. */
  json: boolean;
  /** Print command help without executing a deployment. */
  help: boolean;
  /** Loaded deployment config file, when one was selected. */
  configPath?: string;
  /** Absolute path to the SSH private key used for deployment. */
  keyPath: string;
  /** Optional SSH key passphrase. */
  keyPassphrase?: string;
  /** Optional authentication token for the target server. Prefer env/token-file over argv. */
  token?: string;
  /** When true, run HTTP verification after deploy. */
  verify: boolean;
  /** URL to check during verification. Default: server root. */
  verifyUrl: string;
  /** Expected HTTP status during verification. Default: 200. */
  expectStatus: number;
  /** Maximum public verification attempts. Default: 5. */
  verifyAttempts: number;
  /** Delay between public verification attempts. Default: 1000 ms. */
  verifyIntervalMs: number;
  /** Restore the previous deployment when public verification fails. */
  rollbackOnVerifyFailure: boolean;
  /** Maximum attempts for retryable deployment-busy responses. */
  busyAttempts: number;
  /** Fallback delay when a busy response omits Retry-After. */
  busyIntervalMs: number;
  /** When true, run docker restart via SSH (opt-in). */
  restart: boolean;
  /** Docker container name. Default: ai-group-chat. */
  container: string;
  /** Host path for frontend dist files. Default: /dockerData/ai-group-chat/frontend-dist */
  remoteDist: string;
  /** Container path for frontend dist. Default: /app/frontend/dist */
  remoteTarget: string;
}

interface DeploymentFileConfig {
  server?: string;
  apiPrefix?: string;
  dist?: string;
  key?: string;
  verify?: boolean;
  verifyUrl?: string;
  expectStatus?: number;
  verifyAttempts?: number;
  verifyIntervalMs?: number;
  rollbackOnVerifyFailure?: boolean;
  busyAttempts?: number;
  busyIntervalMs?: number;
}

const DEFAULT_SERVER = "https://chat.example.com";
const DEFAULT_API_PREFIX = "/api/admin/frontend";
const PROJECT_ROOT = findProjectRoot(process.cwd());
const DEFAULT_DIST = path.join(PROJECT_ROOT, "frontend", "dist");
const DEFAULT_CONFIG_PATH = path.join(PROJECT_ROOT, "deploy-frontend.config.json");
const DEFAULT_KEY_PATH = path.join(
  process.env.USERPROFILE ?? process.env.HOME ?? "",
  ".ssh",
  "id_ed25519",
);

/**
 * Parse an argv-style array into an AppConfig.
 *
 * Recognised flags:
 *   --server <url>    Override target server
 *   --dist <path>     Override dist directory
 *   --skip-build      Skip frontend build
 *   --verbose         Enable debug logging
 *   --dry-run         Dry-run mode
 *   --json            Emit JSON output
 *   --key <path>      Path to SSH private key
 *   --token <token>   Auth token for target server
 *
 * Unknown flags and missing option values are rejected before any action runs.
 */
export function buildConfigFromArgs(args: string[]): AppConfig {
  const selectedConfigPath = selectConfigPath(args);
  const fileConfig = selectedConfigPath
    ? readDeploymentConfig(selectedConfigPath)
    : {};
  const configuredServer = fileConfig.server ?? DEFAULT_SERVER;
  const defaultServer = process.env.DEPLOY_FRONTEND_SERVER ?? configuredServer;
  const configDir = selectedConfigPath ? path.dirname(selectedConfigPath) : PROJECT_ROOT;
  const cfg: AppConfig = {
    command: 'full',
    server: defaultServer,
    apiPrefix: process.env.DEPLOY_FRONTEND_API_PREFIX ?? fileConfig.apiPrefix ?? DEFAULT_API_PREFIX,
    distDir: fileConfig.dist
      ? resolveUserPath(fileConfig.dist, configDir)
      : DEFAULT_DIST,
    skipBuild: false,
    verbose: false,
    dryRun: false,
    json: false,
    help: false,
    verify: fileConfig.verify ?? false,
    verifyAttempts: fileConfig.verifyAttempts ?? 5,
    verifyIntervalMs: fileConfig.verifyIntervalMs ?? 1000,
    rollbackOnVerifyFailure: fileConfig.rollbackOnVerifyFailure ?? true,
    busyAttempts: fileConfig.busyAttempts ?? 5,
    busyIntervalMs: fileConfig.busyIntervalMs ?? 1000,
    restart: false,
    container: "ai-group-chat",
    remoteDist: "/dockerData/ai-group-chat/frontend-dist",
    remoteTarget: "/app/frontend/dist",
    verifyUrl: fileConfig.verifyUrl ?? serverRoot(defaultServer),
    expectStatus: fileConfig.expectStatus ?? 200,
    keyPath: fileConfig.key
      ? resolveUserPath(fileConfig.key, configDir)
      : path.resolve(DEFAULT_KEY_PATH),
    token: process.env.DEPLOY_FRONTEND_TOKEN,
    configPath: selectedConfigPath,
  };

  let commandSeen = false;
  let verifyUrlSet = false;
  let cliTokenSource: "argument" | "file" | undefined;
  const nextValue = (flag: string, index: number): string => {
    const value = args[index + 1];
    if (!value || value.startsWith("-")) {
      throw new Error(`Missing value for ${flag}`);
    }
    return value;
  };
  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (!arg.startsWith("-")) {
      if (commandSeen) throw new Error(`Unexpected positional argument: ${arg}`);
      cfg.command = resolveDefaultCommand(arg);
      commandSeen = true;
      continue;
    }
    switch (arg) {
      case "--help":
      case "-h":
        cfg.help = true;
        break;
      case "--server":
        cfg.server = nextValue(arg, i++);
        if (!verifyUrlSet) cfg.verifyUrl = serverRoot(cfg.server);
        break;
      case "--config":
        nextValue(arg, i++);
        break;
      case "--no-config":
        break;
      case "--api-prefix":
        cfg.apiPrefix = nextValue(arg, i++);
        break;
      case "--dist":
        cfg.distDir = path.resolve(nextValue(arg, i++));
        break;
      case "--skip-build":
        cfg.skipBuild = true;
        break;
      case "--verbose":
        cfg.verbose = true;
        break;
      case "--dry-run":
        cfg.dryRun = true;
        break;
      case "--json":
        cfg.json = true;
        break;
      case "--verify":
        cfg.verify = true;
        break;
      case "--no-verify":
        cfg.verify = false;
        break;
      case "--restart":
        cfg.restart = true;
        break;
      case "--verify-url":
        cfg.verifyUrl = nextValue(arg, i++);
        verifyUrlSet = true;
        break;
      case "--expect-status":
        cfg.expectStatus = Number(nextValue(arg, i++));
        break;
      case "--verify-attempts":
        cfg.verifyAttempts = Number(nextValue(arg, i++));
        break;
      case "--verify-interval-ms":
        cfg.verifyIntervalMs = Number(nextValue(arg, i++));
        break;
      case "--no-rollback-on-verify-failure":
        cfg.rollbackOnVerifyFailure = false;
        break;
      case "--rollback-on-verify-failure":
        cfg.rollbackOnVerifyFailure = true;
        break;
      case "--busy-attempts":
        cfg.busyAttempts = Number(nextValue(arg, i++));
        break;
      case "--busy-interval-ms":
        cfg.busyIntervalMs = Number(nextValue(arg, i++));
        break;
      case "--key":
        cfg.keyPath = path.resolve(nextValue(arg, i++));
        break;
      case "--key-passphrase":
        cfg.keyPassphrase = nextValue(arg, i++);
        break;
      case "--token":
        if (cliTokenSource) throw new Error("Use only one of --token or --token-file");
        cfg.token = nextValue(arg, i++);
        cliTokenSource = "argument";
        break;
      case "--token-file": {
        if (cliTokenSource) throw new Error("Use only one of --token or --token-file");
        const tokenPath = path.resolve(nextValue(arg, i++));
        try {
          cfg.token = readFileSync(tokenPath, "utf8").trim();
        } catch (error: any) {
          throw new Error(`Cannot read --token-file ${tokenPath}: ${error.message}`);
        }
        if (!cfg.token) throw new Error(`--token-file is empty: ${tokenPath}`);
        cliTokenSource = "file";
        break;
      }
      case "--container":
        cfg.container = nextValue(arg, i++);
        break;
      case "--remote-dist":
        cfg.remoteDist = nextValue(arg, i++);
        break;
      case "--remote-target":
        cfg.remoteTarget = nextValue(arg, i++);
        break;
      default:
        throw new Error(`Unknown option: ${arg}`);
    }
  }

  cfg.server = validateHttpUrl(cfg.server, "--server").replace(/\/+$/, "");
  cfg.verifyUrl = validateHttpUrl(cfg.verifyUrl, "--verify-url");
  if (!cfg.apiPrefix.startsWith("/api/")) {
    throw new Error("--api-prefix must start with /api/");
  }
  cfg.apiPrefix = cfg.apiPrefix.replace(/\/+$/, "");
  if (!Number.isInteger(cfg.expectStatus) || cfg.expectStatus < 100 || cfg.expectStatus > 599) {
    throw new Error("--expect-status must be an HTTP status between 100 and 599");
  }
  if (!Number.isInteger(cfg.verifyAttempts) || cfg.verifyAttempts < 1 || cfg.verifyAttempts > 20) {
    throw new Error("--verify-attempts must be an integer between 1 and 20");
  }
  if (!Number.isInteger(cfg.verifyIntervalMs) || cfg.verifyIntervalMs < 0 || cfg.verifyIntervalMs > 60_000) {
    throw new Error("--verify-interval-ms must be an integer between 0 and 60000");
  }
  if (!Number.isInteger(cfg.busyAttempts) || cfg.busyAttempts < 1 || cfg.busyAttempts > 20) {
    throw new Error("--busy-attempts must be an integer between 1 and 20");
  }
  if (!Number.isInteger(cfg.busyIntervalMs) || cfg.busyIntervalMs < 0 || cfg.busyIntervalMs > 60_000) {
    throw new Error("--busy-interval-ms must be an integer between 0 and 60000");
  }

  // Fallback: check env var for passphrase
  if (!cfg.keyPassphrase) {
    cfg.keyPassphrase = process.env.SSH_KEY_PASSPHRASE;
  }

  return cfg;
}

function selectConfigPath(args: string[]): string | undefined {
  let cliPath: string | undefined;
  let noConfig = false;

  for (let i = 0; i < args.length; i++) {
    if (args[i] === "--config") {
      if (cliPath) throw new Error("Use --config only once");
      const value = args[i + 1];
      if (!value || value.startsWith("-")) {
        throw new Error("Missing value for --config");
      }
      cliPath = path.resolve(value);
      i++;
    } else if (args[i] === "--no-config") {
      noConfig = true;
    }
  }

  if (noConfig && cliPath) {
    throw new Error("Use only one of --config or --no-config");
  }
  if (noConfig) return undefined;
  if (cliPath) return requireConfigFile(cliPath, "--config");

  if (process.env.DEPLOY_FRONTEND_CONFIG) {
    const envPath = path.resolve(process.env.DEPLOY_FRONTEND_CONFIG);
    return requireConfigFile(envPath, "DEPLOY_FRONTEND_CONFIG");
  }
  return existsSync(DEFAULT_CONFIG_PATH) ? DEFAULT_CONFIG_PATH : undefined;
}

function requireConfigFile(configPath: string, source: string): string {
  if (!existsSync(configPath)) {
    throw new Error(`${source} file not found: ${configPath}`);
  }
  return configPath;
}

function readDeploymentConfig(configPath: string): DeploymentFileConfig {
  let parsed: unknown;
  try {
    parsed = JSON.parse(readFileSync(configPath, "utf8"));
  } catch (error: any) {
    throw new Error(`Cannot read deployment config ${configPath}: ${error.message}`);
  }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error(`Deployment config must contain a JSON object: ${configPath}`);
  }

  const allowed = new Set([
    "server",
    "apiPrefix",
    "dist",
    "key",
    "verify",
    "verifyUrl",
    "expectStatus",
    "verifyAttempts",
    "verifyIntervalMs",
    "rollbackOnVerifyFailure",
    "busyAttempts",
    "busyIntervalMs",
  ]);
  for (const key of Object.keys(parsed)) {
    if (!allowed.has(key)) {
      const secretHint = ["token", "keyPassphrase"].includes(key)
        ? " Secrets must come from the environment, a token file, or an interactive SSH agent."
        : "";
      throw new Error(`Unsupported deployment config key: ${key}.${secretHint}`);
    }
  }

  const config = parsed as Record<string, unknown>;
  for (const key of ["server", "apiPrefix", "dist", "key", "verifyUrl"] as const) {
    if (
      config[key] !== undefined
      && (typeof config[key] !== "string" || config[key].trim() === "")
    ) {
      throw new Error(`Deployment config ${key} must be a non-empty string`);
    }
  }
  for (const key of ["verify", "rollbackOnVerifyFailure"] as const) {
    if (config[key] !== undefined && typeof config[key] !== "boolean") {
      throw new Error(`Deployment config ${key} must be a boolean`);
    }
  }
  for (const key of [
    "expectStatus",
    "verifyAttempts",
    "verifyIntervalMs",
    "busyAttempts",
    "busyIntervalMs",
  ] as const) {
    if (config[key] !== undefined && typeof config[key] !== "number") {
      throw new Error(`Deployment config ${key} must be a number`);
    }
  }
  return config as DeploymentFileConfig;
}

function resolveUserPath(value: string, baseDir: string): string {
  if (value === "~" || value.startsWith("~/") || value.startsWith("~\\")) {
    const home = process.env.USERPROFILE ?? process.env.HOME;
    if (!home) throw new Error(`Cannot expand home-relative path: ${value}`);
    return path.resolve(home, value.slice(2));
  }
  return path.resolve(baseDir, value);
}

function serverRoot(server: string): string {
  return server.replace(/\/+$/, "") + "/";
}

function validateHttpUrl(value: string, flag: string): string {
  let url: URL;
  try {
    url = new URL(value);
  } catch {
    throw new Error(`${flag} must be a valid URL`);
  }
  if (!['http:', 'https:'].includes(url.protocol)) {
    throw new Error(`${flag} must use http or https`);
  }
  return value;
}

function findProjectRoot(start: string): string {
  let current = path.resolve(start);
  while (true) {
    if (existsSync(path.join(current, "frontend", "package.json"))) {
      return current;
    }
    const parent = path.dirname(current);
    if (parent === current) {
      return path.resolve(start);
    }
    current = parent;
  }
}
