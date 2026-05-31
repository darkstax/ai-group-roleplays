import { describe, it, expect } from "vitest";
import type { FullPlanInput, FullPlan } from "../src/commands/full.js";
import { buildFullPlan } from "../src/commands/full.js";

describe("buildFullPlan", () => {
  // ---- default plan (no flags) ----

  it("returns default plan with build, auth, deploy, status when no flags set", () => {
    const input: FullPlanInput = {};
    const plan = buildFullPlan(input);
    expect(plan.steps).toEqual(["build", "auth", "deploy", "status"]);
  });

  // ---- skipBuild ----

  it("omits build step when skipBuild is true", () => {
    const input: FullPlanInput = { skipBuild: true };
    const plan = buildFullPlan(input);
    expect(plan.steps).toEqual(["auth", "deploy", "status"]);
  });

  it("includes build step when skipBuild is false", () => {
    const input: FullPlanInput = { skipBuild: false };
    const plan = buildFullPlan(input);
    expect(plan.steps).toEqual(["build", "auth", "deploy", "status"]);
  });

  // ---- restart ----

  it("appends restart step when restart is true", () => {
    const input: FullPlanInput = { restart: true };
    const plan = buildFullPlan(input);
    expect(plan.steps).toEqual(["build", "auth", "deploy", "status", "restart"]);
  });

  it("does not append restart step when restart is false", () => {
    const input: FullPlanInput = { restart: false };
    const plan = buildFullPlan(input);
    expect(plan.steps).toEqual(["build", "auth", "deploy", "status"]);
  });

  // ---- verify ----

  it("appends verify step when verify is true", () => {
    const input: FullPlanInput = { verify: true };
    const plan = buildFullPlan(input);
    expect(plan.steps).toEqual(["build", "auth", "deploy", "status", "verify"]);
  });

  it("does not append verify step when verify is false", () => {
    const input: FullPlanInput = { verify: false };
    const plan = buildFullPlan(input);
    expect(plan.steps).toEqual(["build", "auth", "deploy", "status"]);
  });

  // ---- combinations ----

  it("appends restart then verify when both are true", () => {
    const input: FullPlanInput = { restart: true, verify: true };
    const plan = buildFullPlan(input);
    expect(plan.steps).toEqual(["build", "auth", "deploy", "status", "restart", "verify"]);
  });

  it("omits build and appends restart when skipBuild and restart are true", () => {
    const input: FullPlanInput = { skipBuild: true, restart: true };
    const plan = buildFullPlan(input);
    expect(plan.steps).toEqual(["auth", "deploy", "status", "restart"]);
  });

  it("omits build and appends verify when skipBuild and verify are true", () => {
    const input: FullPlanInput = { skipBuild: true, verify: true };
    const plan = buildFullPlan(input);
    expect(plan.steps).toEqual(["auth", "deploy", "status", "verify"]);
  });

  it("omits build and appends restart and verify when all flags are set", () => {
    const input: FullPlanInput = { skipBuild: true, restart: true, verify: true };
    const plan = buildFullPlan(input);
    expect(plan.steps).toEqual(["auth", "deploy", "status", "restart", "verify"]);
  });

  // ---- input immutability ----

  it("does not mutate the input object", () => {
    const input: FullPlanInput = { skipBuild: true, restart: true };
    const snapshot = { ...input };
    buildFullPlan(input);
    expect(input).toEqual(snapshot);
  });

  // ---- output shape ----

  it("returns an object with a steps array", () => {
    const plan = buildFullPlan({});
    expect(plan).toHaveProperty("steps");
    expect(Array.isArray(plan.steps)).toBe(true);
  });

  it("always includes auth, deploy, status in every plan", () => {
    const plans = [
      buildFullPlan({}),
      buildFullPlan({ skipBuild: true }),
      buildFullPlan({ restart: true }),
      buildFullPlan({ verify: true }),
      buildFullPlan({ skipBuild: true, restart: true, verify: true }),
    ];
    for (const plan of plans) {
      expect(plan.steps).toContain("auth");
      expect(plan.steps).toContain("deploy");
      expect(plan.steps).toContain("status");
    }
  });
});
