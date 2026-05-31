import { describe, it, expect } from "vitest";
import { shouldRunBuild } from "../src/buildRunner.js";

describe("shouldRunBuild", () => {
  it("returns true when skipBuild is false", () => {
    expect(shouldRunBuild(false)).toBe(true);
  });

  it("returns false when skipBuild is true", () => {
    expect(shouldRunBuild(true)).toBe(false);
  });
});
