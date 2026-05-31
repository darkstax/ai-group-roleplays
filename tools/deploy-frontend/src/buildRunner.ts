/**
 * Determines whether a local frontend build should be executed.
 *
 * Returns true when the build step should run (i.e. skipBuild is false),
 * and false when the caller has requested the build step be skipped.
 */
export function shouldRunBuild(skipBuild: boolean): boolean {
  return !skipBuild;
}
