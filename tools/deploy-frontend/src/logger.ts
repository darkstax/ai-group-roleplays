/**
 * Lightweight logger with verbose gating.
 *
 * Levels: error > warn > info > debug
 * - info  : always printed (progress, status)
 * - debug : printed only when verbose = true
 * - warn  : always printed, prefixed with [WARN]
 * - error : always printed, prefixed with [ERROR]
 */

export type LogLevel = "debug" | "info" | "warn" | "error";

let _verbose = false;
let _quiet = false;

/** Set global verbose flag (called from config parsing). */
export function setVerbose(v: boolean): void {
  _verbose = v;
}

/** Get current verbose setting. */
export function isVerbose(): boolean {
  return _verbose;
}

export function setQuiet(value: boolean): void {
  _quiet = value;
}

function fmt(prefix: string, msg: string): string {
  return prefix ? `${prefix} ${msg}` : msg;
}

export const logger = {
  debug(msg: string): void {
    if (_verbose && !_quiet) {
      console.log(fmt("[DEBUG]", msg));
    }
  },

  info(msg: string): void {
    if (!_quiet) console.log(fmt("[deploy-frontend]", msg));
  },

  warn(msg: string): void {
    console.warn(fmt("[WARN]", msg));
  },

  error(msg: string): void {
    console.error(fmt("[ERROR]", msg));
  },
};

/** Convenience: log an area-tagged message at info level. */
export function log(area: string, msg: string): void {
  if (!_quiet) console.log(`[${area}] ${msg}`);
}

/** Convenience: log an area-tagged message at error level. */
export function error(area: string, msg: string): void {
  console.error(`[${area}] ${msg}`);
}
