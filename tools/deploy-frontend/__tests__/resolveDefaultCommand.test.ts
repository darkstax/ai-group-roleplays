import { describe, it, expect } from "vitest";
import { resolveDefaultCommand } from "../src/index.js";

describe("resolveDefaultCommand", () => {
  it("returns 'full' when no arguments provided", () => {
    expect(resolveDefaultCommand([])).toBe("full");
  });

  it("returns 'full' when first arg is a flag (starts with -)", () => {
    expect(resolveDefaultCommand(["--verbose"])).toBe("full");
    expect(resolveDefaultCommand(["-v"])).toBe("full");
  });

  it("returns the explicit command when first arg is not a flag", () => {
    expect(resolveDefaultCommand(["assets"])).toBe("assets");
    expect(resolveDefaultCommand(["build"])).toBe("build");
    expect(resolveDefaultCommand(["status", "--json"])).toBe("status");
  });

  it("returns 'full' for undefined/empty process.argv edge case", () => {
    // process.argv.slice(2) on bare invocation yields []
    expect(resolveDefaultCommand([])).toBe("full");
  });
});
