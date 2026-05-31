import path from "node:path";

// ---------------------------------------------------------------------------
// Command resolution (Task 1)
// ---------------------------------------------------------------------------

export type CommandName = 'full' | 'build' | 'deploy' | 'status' | 'restart' | 'verify'

export function resolveDefaultCommand(input: string | undefined): CommandName {
  if (!input) return 'full'
  const allowed: CommandName[] = ['full', 'build', 'deploy', 'status', 'restart', 'verify']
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
  /** Target server URL. Default: https://chat.stxload.icu */
  server: string;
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
  /** Absolute path to the SSH private key used for deployment. */
  keyPath: string;
  /** Optional SSH key passphrase. */
  keyPassphrase?: string;
  /** Optional authentication token for the target server. */
  token?: string;
  /** When true, run HTTP verification after deploy. */
  verify: boolean;
  /** URL to check during verification. Default: server root. */
  verifyUrl: string;
  /** Expected HTTP status during verification. Default: 200. */
  expectStatus: number;
  /** When true, run docker restart via SSH (opt-in). */
  restart: boolean;
  /** Docker container name. Default: ai-group-chat. */
  container: string;
  /** Host path for frontend dist files. Default: /dockerData/ai-group-chat/frontend-dist */
  remoteDist: string;
  /** Container path for frontend dist. Default: /app/frontend/dist */
  remoteTarget: string;
}

const DEFAULT_SERVER = "https://chat.stxload.icu";
const DEFAULT_DIST = "./frontend/dist";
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
 * Unknown flags are silently ignored.
 */
export function buildConfigFromArgs(args: string[]): AppConfig {
  const cfg: AppConfig = {
    command: 'full',
    server: DEFAULT_SERVER,
    distDir: path.resolve(DEFAULT_DIST),
    skipBuild: false,
    verbose: false,
    dryRun: false,
    json: false,
    verify: false,
    restart: false,
    container: "ai-group-chat",
    remoteDist: "/dockerData/ai-group-chat/frontend-dist",
    remoteTarget: "/app/frontend/dist",
    verifyUrl: DEFAULT_SERVER + "/",
    expectStatus: 200,
    keyPath: path.resolve(DEFAULT_KEY_PATH),
  };

  // Extract first positional argument as command (skip flags and their values).
  const BOOLEAN_FLAGS = new Set([
    '--skip-build', '--verbose', '--dry-run', '--json',
    '--verify', '--restart',
  ]);
  let positionalArg: string | undefined;
  for (let i = 0; i < args.length; i++) {
    if (args[i].startsWith('--')) {
      if (!BOOLEAN_FLAGS.has(args[i])) {
        i++; // skip the flag's value
      }
    } else {
      positionalArg = args[i];
      break;
    }
  }
  if (positionalArg) {
    cfg.command = resolveDefaultCommand(positionalArg);
  }

  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    switch (arg) {
      case "--server":
        if (i + 1 < args.length) cfg.server = args[++i];
        break;
      case "--dist":
        if (i + 1 < args.length) cfg.distDir = path.resolve(args[++i]);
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
      case "--restart":
        cfg.restart = true;
        break;
      case "--verify-url":
        if (i + 1 < args.length) cfg.verifyUrl = args[++i];
        break;
      case "--expect-status":
        if (i + 1 < args.length) cfg.expectStatus = Number(args[++i]) || 200;
        break;
      case "--key":
        if (i + 1 < args.length) cfg.keyPath = path.resolve(args[++i]);
        break;
      case "--key-passphrase":
        if (i + 1 < args.length) cfg.keyPassphrase = args[++i];
        break;
      case "--token":
        if (i + 1 < args.length) cfg.token = args[++i];
        break;
      case "--container":
        if (i + 1 < args.length) cfg.container = args[++i];
        break;
      case "--remote-dist":
        if (i + 1 < args.length) cfg.remoteDist = args[++i];
        break;
      case "--remote-target":
        if (i + 1 < args.length) cfg.remoteTarget = args[++i];
        break;
      default:
        break;
    }
  }

  // Fallback: check env var for passphrase
  if (!cfg.keyPassphrase) {
    cfg.keyPassphrase = process.env.SSH_KEY_PASSPHRASE;
  }

  return cfg;
}
