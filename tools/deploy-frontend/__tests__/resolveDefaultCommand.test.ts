import { describe, it, expect } from "vitest";
import { resolveDefaultCommand } from "../src/config.js";

describe("resolveDefaultCommand", () => {
  it("returns 'full' when no command provided", () => {
    expect(resolveDefaultCommand(undefined)).toBe("full");
  });

  it("returns the explicit command when valid", () => {
    expect(resolveDefaultCommand("build")).toBe("build");
    expect(resolveDefaultCommand("deploy")).toBe("deploy");
    expect(resolveDefaultCommand("status")).toBe("status");
    expect(resolveDefaultCommand("restart")).toBe("restart");
    expect(resolveDefaultCommand("verify")).toBe("verify");
    expect(resolveDefaultCommand("full")).toBe("full");
  });

  it("throws error for invalid command", () => {
    expect(() => resolveDefaultCommand("--verbose")).toThrowError("Unknown command: --verbose");
    expect(() => resolveDefaultCommand("-v")).toThrowError("Unknown command: -v");
    expect(() => resolveDefaultCommand("assets")).toThrowError("Unknown command: assets");
  });
});
