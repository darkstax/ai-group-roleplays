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
}

const DEFAULT_SERVER = "https://chat.stxload.icu";
const DEFAULT_DIST = "./frontend/dist";

/**
 * Parse an argv-style array into an AppConfig.
 *
 * Recognised flags:
 *   --server <url>    Override target server
 *   --dist <path>     Override dist directory
 *   --skip-build      Skip frontend build
 *   --verbose         Enable debug logging
 *   --dry-run         Dry-run mode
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
  };

  // Extract first positional argument as command (skip flags and their values).
  // Known boolean flags do NOT consume the next arg; all other -- flags do
  // (conservatively treating unknown flags as value-taking).
  const BOOLEAN_FLAGS = new Set(['--skip-build', '--verbose', '--dry-run']);
  let positionalArg: string | undefined;
  for (let i = 0; i < args.length; i++) {
    if (args[i].startsWith('--')) {
      if (!BOOLEAN_FLAGS.has(args[i])) {
        i++; // skip the flag's value (known or unknown)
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
        if (i + 1 < args.length) {
          cfg.server = args[++i];
        }
        break;
      case "--dist":
        if (i + 1 < args.length) {
          cfg.distDir = path.resolve(args[++i]);
        }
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
      default:
        // silently ignore unknown flags
        break;
    }
  }

  return cfg;
}
