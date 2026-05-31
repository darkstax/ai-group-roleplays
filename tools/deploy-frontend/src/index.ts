/**
 * Resolve the effective command from CLI arguments.
 *
 * Rules:
 * - Empty args (bare invocation)  → "full"
 * - First arg starts with "-"    → "full" (it's a flag, not a command)
 * - Otherwise                    → the first arg (explicit command)
 */
export function resolveDefaultCommand(argv: string[]): string {
  if (argv.length === 0) return "full";
  if (argv[0].startsWith("-")) return "full";
  return argv[0];
}
