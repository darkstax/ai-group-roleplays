import { describe, it, expect } from "vitest";
import path from "node:path";
import fs from "node:fs";
import os from "node:os";
import { resolveDefaultCommand, buildConfigFromArgs } from "../src/config.js";

describe("resolveDefaultCommand", () => {
  it("returns 'full' when no command provided", () => {
    expect(resolveDefaultCommand(undefined)).toBe("full");
  });

  it("returns the explicit command when valid", () => {
    expect(resolveDefaultCommand("build")).toBe("build");
    expect(resolveDefaultCommand("deploy")).toBe("deploy");
    expect(resolveDefaultCommand("status")).toBe("status");
    expect(resolveDefaultCommand("rollback")).toBe("rollback");
    expect(resolveDefaultCommand("doctor")).toBe("doctor");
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
  it('returns defaults when no args provided', () => {
    const cfg = buildConfigFromArgs([]);
    expect(cfg.command).toBe('full');
    expect(cfg.server).toBe('https://chat.example.com');
    expect(cfg.apiPrefix).toBe('/api/admin/frontend');
    expect(cfg.distDir).toBe(path.resolve('../..', 'frontend/dist'));
    expect(cfg.skipBuild).toBe(false);
    expect(cfg.verbose).toBe(false);
    expect(cfg.dryRun).toBe(false);
    expect(cfg.json).toBe(false);
    expect(cfg.keyPath).toBe(
      path.join(process.env.USERPROFILE ?? process.env.HOME ?? "", ".ssh", "id_ed25519")
    );
    expect(cfg.token).toBeUndefined();
    expect(cfg.verifyAttempts).toBe(5);
    expect(cfg.verifyIntervalMs).toBe(1000);
    expect(cfg.busyAttempts).toBe(5);
    expect(cfg.busyIntervalMs).toBe(1000);
    expect(cfg.rollbackOnVerifyFailure).toBe(true);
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

  it("sets json to true when --json is present", () => {
    const cfg = buildConfigFromArgs(["--json"]);
    expect(cfg.json).toBe(true);
  });

  it("overrides keyPath via --key <path>", () => {
    const cfg = buildConfigFromArgs(["--key", "/home/user/.ssh/custom_key"]);
    expect(cfg.keyPath).toBe(path.resolve("/home/user/.ssh/custom_key"));
  });

  it("sets token via --token <value>", () => {
    const cfg = buildConfigFromArgs(["--token", "my-secret-token"]);
    expect(cfg.token).toBe("my-secret-token");
  });

  it("reads a token from --token-file without keeping the path as the secret", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-token-"));
    const tokenFile = path.join(dir, "token");
    try {
      fs.writeFileSync(tokenFile, "token-from-file\n", { mode: 0o600 });
      const cfg = buildConfigFromArgs(["--token-file", tokenFile]);
      expect(cfg.token).toBe("token-from-file");
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });

  it("loads repeatable deployment defaults from an explicit config file", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-config-"));
    const configFile = path.join(dir, "deploy.json");
    try {
      fs.writeFileSync(configFile, JSON.stringify({
        server: "https://configured.example/",
        apiPrefix: "/api/admin/frontend-v2",
        dist: "./web/dist",
        key: "./keys/deploy",
        verify: true,
        verifyUrl: "https://cdn.example/health",
        expectStatus: 204,
        verifyAttempts: 8,
        verifyIntervalMs: 250,
        busyAttempts: 7,
        busyIntervalMs: 125,
        rollbackOnVerifyFailure: false,
      }));

      const cfg = buildConfigFromArgs(["--config", configFile]);
      expect(cfg.configPath).toBe(configFile);
      expect(cfg.server).toBe("https://configured.example");
      expect(cfg.apiPrefix).toBe("/api/admin/frontend-v2");
      expect(cfg.distDir).toBe(path.join(dir, "web", "dist"));
      expect(cfg.keyPath).toBe(path.join(dir, "keys", "deploy"));
      expect(cfg.verify).toBe(true);
      expect(cfg.verifyUrl).toBe("https://cdn.example/health");
      expect(cfg.expectStatus).toBe(204);
      expect(cfg.verifyAttempts).toBe(8);
      expect(cfg.verifyIntervalMs).toBe(250);
      expect(cfg.busyAttempts).toBe(7);
      expect(cfg.busyIntervalMs).toBe(125);
      expect(cfg.rollbackOnVerifyFailure).toBe(false);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });

  it("lets command-line flags override config file values", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-config-"));
    const configFile = path.join(dir, "deploy.json");
    try {
      fs.writeFileSync(configFile, JSON.stringify({
        server: "https://configured.example",
        verify: true,
        rollbackOnVerifyFailure: false,
      }));

      const cfg = buildConfigFromArgs([
        "--config", configFile,
        "--server", "https://cli.example",
        "--no-verify",
        "--rollback-on-verify-failure",
      ]);
      expect(cfg.server).toBe("https://cli.example");
      expect(cfg.verifyUrl).toBe("https://cli.example/");
      expect(cfg.verify).toBe(false);
      expect(cfg.rollbackOnVerifyFailure).toBe(true);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });

  it("loads DEPLOY_FRONTEND_CONFIG and allows --no-config to bypass it", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-config-"));
    const configFile = path.join(dir, "deploy.json");
    const previous = process.env.DEPLOY_FRONTEND_CONFIG;
    try {
      fs.writeFileSync(configFile, JSON.stringify({ server: "https://env-config.example" }));
      process.env.DEPLOY_FRONTEND_CONFIG = configFile;
      expect(buildConfigFromArgs([]).server).toBe("https://env-config.example");
      expect(buildConfigFromArgs(["--no-config"]).server).toBe("https://chat.example.com");
    } finally {
      if (previous === undefined) delete process.env.DEPLOY_FRONTEND_CONFIG;
      else process.env.DEPLOY_FRONTEND_CONFIG = previous;
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });

  it("rejects secrets, unknown keys, invalid types, and missing config files", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-config-"));
    const configFile = path.join(dir, "deploy.json");
    try {
      fs.writeFileSync(configFile, JSON.stringify({ token: "must-not-be-persisted" }));
      expect(() => buildConfigFromArgs(["--config", configFile]))
        .toThrow(/Secrets must come from the environment/);

      fs.writeFileSync(configFile, JSON.stringify({ verifyAttempts: "five" }));
      expect(() => buildConfigFromArgs(["--config", configFile]))
        .toThrow("Deployment config verifyAttempts must be a number");

      fs.writeFileSync(configFile, JSON.stringify({ server: "" }));
      expect(() => buildConfigFromArgs(["--config", configFile]))
        .toThrow("Deployment config server must be a non-empty string");

      fs.writeFileSync(configFile, JSON.stringify({ typo: true }));
      expect(() => buildConfigFromArgs(["--config", configFile]))
        .toThrow("Unsupported deployment config key: typo");

      expect(() => buildConfigFromArgs(["--config", path.join(dir, "missing.json")]))
        .toThrow(/file not found/);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });

  it("rejects ambiguous or empty token-file input", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-token-"));
    const tokenFile = path.join(dir, "token");
    try {
      fs.writeFileSync(tokenFile, "");
      expect(() => buildConfigFromArgs(["--token-file", tokenFile])).toThrow(/is empty/);
      fs.writeFileSync(tokenFile, "file-token");
      expect(() => buildConfigFromArgs([
        "--token", "argv-token", "--token-file", tokenFile,
      ])).toThrow(/Use only one/);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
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
      "--json",
      "--key",
      "/keys/deploy",
      "--token",
      "tok123",
    ]);
    expect(cfg.skipBuild).toBe(true);
    expect(cfg.verbose).toBe(true);
    expect(cfg.server).toBe("https://custom.host");
    expect(cfg.distDir).toBe(path.resolve("./build/output"));
    expect(cfg.json).toBe(true);
    expect(cfg.keyPath).toBe(path.resolve("/keys/deploy"));
    expect(cfg.token).toBe("tok123");
  });

  it('extracts first positional argument as command', () => {
    const cfg = buildConfigFromArgs(['build']);
    expect(cfg.command).toBe('build');
  });

  it('resolves positional command among flags', () => {
    const cfg = buildConfigFromArgs(['--verbose', 'deploy', '--dry-run']);
    expect(cfg.command).toBe('deploy');
    expect(cfg.verbose).toBe(true);
    expect(cfg.dryRun).toBe(true);
  });

  it('throws on invalid positional command', () => {
    expect(() => buildConfigFromArgs(['bogus'])).toThrowError('Unknown command: bogus');
  });

  it('rejects unknown flags so typos cannot trigger a deployment', () => {
    expect(() => buildConfigFromArgs(["--unknown-flag", "value"])).toThrowError(
      "Unknown option: --unknown-flag",
    );
  });

  it('validates options that require values', () => {
    expect(() => buildConfigFromArgs(["--server"])).toThrowError(
      "Missing value for --server",
    );
  });

  it('keeps verify URL aligned with an overridden server', () => {
    const cfg = buildConfigFromArgs(["--server", "https://custom.example"]);
    expect(cfg.verifyUrl).toBe("https://custom.example/");
  });

  it('configures bounded verification retries and optional rollback suppression', () => {
    const cfg = buildConfigFromArgs([
      "--verify-attempts", "3",
      "--verify-interval-ms", "25",
      "--no-rollback-on-verify-failure",
    ]);
    expect(cfg.verifyAttempts).toBe(3);
    expect(cfg.verifyIntervalMs).toBe(25);
    expect(cfg.rollbackOnVerifyFailure).toBe(false);
  });

  it('configures bounded deployment-busy retries', () => {
    const cfg = buildConfigFromArgs([
      "--busy-attempts", "4",
      "--busy-interval-ms", "25",
    ]);
    expect(cfg.busyAttempts).toBe(4);
    expect(cfg.busyIntervalMs).toBe(25);
  });

  it('rejects unsafe verification retry values', () => {
    expect(() => buildConfigFromArgs(["--verify-attempts", "0"]))
      .toThrow("--verify-attempts must be an integer between 1 and 20");
    expect(() => buildConfigFromArgs(["--verify-interval-ms", "60001"]))
      .toThrow("--verify-interval-ms must be an integer between 0 and 60000");
  });

  it('rejects unsafe deployment-busy retry values', () => {
    expect(() => buildConfigFromArgs(["--busy-attempts", "0"]))
      .toThrow("--busy-attempts must be an integer between 1 and 20");
    expect(() => buildConfigFromArgs(["--busy-interval-ms", "60001"]))
      .toThrow("--busy-interval-ms must be an integer between 0 and 60000");
  });
});
