import { describe, it, expect } from "vitest";
import path from "node:path";
import { resolveDefaultCommand, buildConfigFromArgs } from "../src/config.js";
import type { AppConfig } from "../src/config.js";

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

describe("buildConfigFromArgs", () => {
  it("returns defaults when no args provided", () => {
    const cfg = buildConfigFromArgs([]);
    expect(cfg.server).toBe("https://chat.stxload.icu");
    expect(cfg.distDir).toBe(path.resolve("./frontend/dist"));
    expect(cfg.skipBuild).toBe(false);
    expect(cfg.verbose).toBe(false);
    expect(cfg.dryRun).toBe(false);
  });

  it("sets skipBuild to true when --skip-build is present", () => {
    const cfg = buildConfigFromArgs(["--skip-build"]);
    expect(cfg.skipBuild).toBe(true);
  });

  it("sets verbose to true when --verbose is present", () => {
    const cfg = buildConfigFromArgs(["--verbose"]);
    expect(cfg.verbose).toBe(true);
  });

  it("sets dryRun to true when --dry-run is present", () => {
    const cfg = buildConfigFromArgs(["--dry-run"]);
    expect(cfg.dryRun).toBe(true);
  });

  it("overrides server via --server <url>", () => {
    const cfg = buildConfigFromArgs(["--server", "https://example.com"]);
    expect(cfg.server).toBe("https://example.com");
  });

  it("overrides distDir via --dist <path>", () => {
    const cfg = buildConfigFromArgs(["--dist", "/tmp/out"]);
    expect(cfg.distDir).toBe(path.resolve("/tmp/out"));
  });

  it("combines multiple flags", () => {
    const cfg = buildConfigFromArgs([
      "--skip-build",
      "--verbose",
      "--server",
      "https://custom.host",
      "--dist",
      "./build/output",
    ]);
    expect(cfg.skipBuild).toBe(true);
    expect(cfg.verbose).toBe(true);
    expect(cfg.server).toBe("https://custom.host");
    expect(cfg.distDir).toBe(path.resolve("./build/output"));
  });

  it("ignores unknown flags", () => {
    const cfg = buildConfigFromArgs(["--unknown-flag", "value"]);
    expect(cfg.server).toBe("https://chat.stxload.icu");
    expect(cfg.skipBuild).toBe(false);
  });
});
