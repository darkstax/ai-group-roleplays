// ---------------------------------------------------------------------------
// Full pipeline orchestration (Task 6)
//
// Pure module — builds a step plan without executing anything.
// ---------------------------------------------------------------------------

/**
 * A single step name in the full deployment pipeline.
 */
export type StepName = "build" | "auth" | "deploy" | "status" | "restart" | "verify";

/**
 * Input flags that influence which steps are included in the plan.
 */
export interface FullPlanInput {
  /** When true, omit the build step. Default: false. */
  skipBuild?: boolean;
  /** When true, append the restart step after status. Default: false. */
  restart?: boolean;
  /** When true, append the verify step after (optional) restart. Default: false. */
  verify?: boolean;
}

/**
 * The computed deployment plan.
 */
export interface FullPlan {
  /** Ordered list of step names to execute. */
  steps: StepName[];
}

/**
 * Build a deployment plan from the given input flags.
 *
 * Default steps: build → auth → deploy → status.
 *
 * Adjustments:
 * - `skipBuild: true`  → omit "build"
 * - `restart: true`    → append "restart" after status
 * - `verify: true`     → append "verify" after (optional) restart
 */
export function buildFullPlan(input: FullPlanInput): FullPlan {
  const steps: StepName[] = [];

  if (!input.skipBuild) {
    steps.push("build");
  }

  steps.push("auth", "deploy", "status");

  if (input.restart) {
    steps.push("restart");
  }

  if (input.verify) {
    steps.push("verify");
  }

  return { steps };
}
