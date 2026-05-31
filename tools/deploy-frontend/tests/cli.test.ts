import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { run } from "../src/cli.js";
import { setVerbose } from "../src/logger.js";

// ---------------------------------------------------------------------------
// Capture console.log output for dry-run assertions
// ---------------------------------------------------------------------------
let logSpy: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  logSpy = vi.spyOn(console, "log").mockImplementation(() => {});
});

afterEach(() => {
  logSpy.mockRestore();
  setVerbose(false);
});

describe("run()", () => {
  // ---- default command resolution ----

  it("resolves empty args to command='full'", () => {
    const cfg = run([]);
    expect(cfg.command).toBe("full");
  });

  it("resolves explicit 'full' command", () => {
    const cfg = run(["full"]);
    expect(cfg.command).toBe("full");
  });

  it("resolves each valid command", () => {
    for (const cmd of ["full", "build", "deploy", "status", "restart", "verify"] as const) {
      const cfg = run([cmd]);
      expect(cfg.command).toBe(cmd);
    }
  });

  // ---- flag wiring to config ----

  it("wires --verbose to config.verbose", () => {
    const cfg = run(["--verbose"]);
    expect(cfg.verbose).toBe(true);
  });

  it("wires --skip-build to config.skipBuild", () => {
    const cfg = run(["--skip-build"]);
    expect(cfg.skipBuild).toBe(true);
  });

  it("wires --dry-run to config.dryRun", () => {
    const cfg = run(["--dry-run"]);
    expect(cfg.dryRun).toBe(true);
  });

  it("wires --json to config.json", () => {
    const cfg = run(["--json"]);
    expect(cfg.json).toBe(true);
  });

  it("wires --server to config.server", () => {
    const cfg = run(["--server", "https://custom.example"]);
    expect(cfg.server).toBe("https://custom.example");
  });

  it("wires --token to config.token", () => {
    const cfg = run(["--token", "abc123"]);
    expect(cfg.token).toBe("abc123");
  });

  it("defaults config fields when no flags given", () => {
    const cfg = run([]);
    expect(cfg.server).toBe("https://chat.stxload.icu");
    expect(cfg.skipBuild).toBe(false);
    expect(cfg.verbose).toBe(false);
    expect(cfg.dryRun).toBe(false);
    expect(cfg.json).toBe(false);
    expect(cfg.token).toBeUndefined();
  });

  // ---- dry-run output ----

  it("outputs JSON to stdout when --dry-run is set", () => {
    run(["--dry-run"]);
    expect(logSpy).toHaveBeenCalledOnce();
    const output = JSON.parse(logSpy.mock.calls[0][0] as string);
    expect(output.dryRun).toBe(true);
  });

  it("dry-run output includes config fields and plan", () => {
    run(["--dry-run"]);
    const output = JSON.parse(logSpy.mock.calls[0][0] as string);
    expect(output).toHaveProperty("command");
    expect(output).toHaveProperty("server");
    expect(output).toHaveProperty("distDir");
    expect(output).toHaveProperty("skipBuild");
    expect(output).toHaveProperty("verbose");
    expect(output).toHaveProperty("dryRun");
    expect(output).toHaveProperty("json");
    expect(output).toHaveProperty("keyPath");
    expect(output).toHaveProperty("plan");
    expect(Array.isArray(output.plan)).toBe(true);
  });

  it("dry-run default plan is [build, auth, deploy, status]", () => {
    run(["--dry-run"]);
    const output = JSON.parse(logSpy.mock.calls[0][0] as string);
    expect(output.plan).toEqual(["build", "auth", "deploy", "status"]);
  });

  it("dry-run with --skip-build omits build step from plan", () => {
    run(["--dry-run", "--skip-build"]);
    const output = JSON.parse(logSpy.mock.calls[0][0] as string);
    expect(output.plan).toEqual(["auth", "deploy", "status"]);
  });

  it("dry-run with explicit 'full' command still works", () => {
    run(["full", "--dry-run"]);
    const output = JSON.parse(logSpy.mock.calls[0][0] as string);
    expect(output.command).toBe("full");
    expect(output.plan).toEqual(["build", "auth", "deploy", "status"]);
  });

  it("dry-run respects command + flags combined", () => {
    run(["build", "--dry-run", "--verbose"]);
    const cfg_raw = JSON.parse(logSpy.mock.calls[0][0] as string);
    expect(cfg_raw.command).toBe("build");
    expect(cfg_raw.verbose).toBe(true);
    expect(cfg_raw.dryRun).toBe(true);
  });

  // ---- non-dry-run behavior ----

  it("does not output dry-run JSON when --dry-run is not set", () => {
    run([]);
    // Should not log the JSON plan
    for (const call of logSpy.mock.calls) {
      const msg = call[0] as string;
      // Non-dry-run mode doesn't print JSON; the entry point handles that
      // but in tests we only call run(), not the entry-point block
      expect(() => JSON.parse(msg)).toThrow();
    }
  });

  // ---- invalid command ----

  it("throws on invalid command", () => {
    expect(() => run(["bogus"])).toThrow("Unknown command: bogus");
  });
});
