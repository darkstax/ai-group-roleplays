import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { run } from "../src/cli.js";
import { setQuiet, setVerbose } from "../src/logger.js";


let logSpy: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  logSpy = vi.spyOn(console, "log").mockImplementation(() => {});
});

afterEach(() => {
  logSpy.mockRestore();
  setVerbose(false);
  setQuiet(false);
  process.exitCode = 0;
});

describe("run()", () => {
  it("prints the default full plan without executing in dry-run mode", async () => {
    const config = await run(["--dry-run"]);
    const output = JSON.parse(logSpy.mock.calls[0][0] as string);

    expect(config.command).toBe("full");
    expect(output.plan).toEqual(["build", "auth", "deploy", "status"]);
    expect(output.apiPrefix).toBe("/api/admin/frontend");
    expect(output.busyAttempts).toBe(5);
    expect(output.busyIntervalMs).toBe(1000);
  });

  it("resolves every supported command in dry-run mode", async () => {
    for (const command of [
      "full",
      "build",
      "deploy",
      "status",
      "rollback",
      "doctor",
      "restart",
      "verify",
    ] as const) {
      const config = await run([command, "--dry-run"]);
      expect(config.command).toBe(command);
    }
  });

  it("omits build from a skip-build dry run", async () => {
    await run(["--dry-run", "--skip-build"]);
    const output = JSON.parse(logSpy.mock.calls[0][0] as string);
    expect(output.plan).toEqual(["auth", "deploy", "status"]);
  });

  it("prints the command-specific rollback plan", async () => {
    await run(["rollback", "--dry-run"]);
    const output = JSON.parse(logSpy.mock.calls[0][0] as string);
    expect(output.plan).toEqual(["auth", "rollback"]);
  });

  it("prints every read-only doctor step in dry-run mode", async () => {
    await run(["doctor", "--dry-run"]);
    const output = JSON.parse(logSpy.mock.calls[0][0] as string);
    expect(output.plan).toEqual(["local", "auth", "status", "verify"]);
  });

  it("does not expose a supplied token in dry-run output", async () => {
    await run(["--dry-run", "--token", "secret-token"]);
    const output = JSON.parse(logSpy.mock.calls[0][0] as string);
    expect(output.tokenProvided).toBe(true);
    expect(JSON.stringify(output)).not.toContain("secret-token");
  });

  it("reports the selected config file without exposing secret material", async () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-config-"));
    const configFile = path.join(dir, "deploy.json");
    try {
      fs.writeFileSync(configFile, JSON.stringify({
        server: "https://configured.example",
        key: "./deploy-key",
      }));
      await run(["--dry-run", "--config", configFile, "--token", "secret-token"]);
      const output = JSON.parse(logSpy.mock.calls[0][0] as string);
      expect(output.configPath).toBe(configFile);
      expect(output.server).toBe("https://configured.example");
      expect(output.keyPath).toBe(path.join(dir, "deploy-key"));
      expect(output.verify).toBe(false);
      expect(output.verifyUrl).toBe("https://configured.example/");
      expect(output.expectStatus).toBe(200);
      expect(JSON.stringify(output)).not.toContain("secret-token");
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });

  it("prints help without executing a command", async () => {
    const config = await run(["--help"]);
    expect(config.help).toBe(true);
    expect(logSpy.mock.calls[0][0]).toContain("deploy-frontend [command]");
    expect(process.exitCode).toBe(0);
  });

  it("rejects invalid commands", async () => {
    await expect(run(["bogus"])).rejects.toThrow("Unknown command: bogus");
  });

  it("rejects unknown options", async () => {
    await expect(run(["--dry-rnu"])).rejects.toThrow("Unknown option: --dry-rnu");
  });
});
