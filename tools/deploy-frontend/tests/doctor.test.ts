import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";

import { runDoctor } from "../src/commands/doctor.js";
import { buildConfigFromArgs } from "../src/config.js";

describe("deployment doctor", () => {
  let server: http.Server;
  let serverUrl = "";
  let distDir = "";
  let requests: Array<{ method: string; path: string }> = [];
  let statusCode = 200;
  let publicStatus = 200;

  beforeEach(async () => {
    requests = [];
    statusCode = 200;
    publicStatus = 200;
    distDir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-doctor-"));
    fs.writeFileSync(path.join(distDir, "index.html"), "<main>ready</main>");
    vi.spyOn(console, "log").mockImplementation(() => {});
    vi.spyOn(console, "error").mockImplementation(() => {});

    server = http.createServer((request, response) => {
      const requestPath = request.url || "/";
      requests.push({ method: request.method || "GET", path: requestPath });
      if (requestPath.endsWith("/api/admin/frontend/status")) {
        response.statusCode = statusCode;
        response.setHeader("Content-Type", "application/json");
        response.end(statusCode === 200
          ? JSON.stringify({
              file_count: 2,
              total_size_mb: 0.01,
              last_modified: "2026-07-16T00:00:00Z",
              files: ["index.html", "assets/app.js"],
              release_id: `sha256:${"a".repeat(64)}`,
              rollback_available: true,
            })
          : JSON.stringify({ detail: "deploy API disabled" }));
        return;
      }
      response.statusCode = publicStatus;
      response.end(publicStatus === 200 ? "healthy" : "unavailable");
    });
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    const address = server.address();
    if (!address || typeof address === "string") throw new Error("test server did not bind");
    serverUrl = `http://127.0.0.1:${address.port}`;
  });

  afterEach(async () => {
    vi.restoreAllMocks();
    fs.rmSync(distDir, { recursive: true, force: true });
    await new Promise<void>((resolve, reject) =>
      server.close((error) => error ? reject(error) : resolve()),
    );
  });

  it("checks the complete deployment path without mutating the remote frontend", async () => {
    const config = buildConfigFromArgs([
      "doctor",
      "--skip-build",
      "--server", serverUrl,
      "--token", "elevated-secret-token",
      "--dist", distDir,
      "--verify-attempts", "1",
      "--verify-interval-ms", "0",
    ]);

    const result = await runDoctor(config);

    expect(result.ok).toBe(true);
    expect(result.checks.map((check) => [check.name, check.status])).toEqual([
      ["config", "ok"],
      ["build", "warning"],
      ["dist", "ok"],
      ["credentials", "ok"],
      ["auth", "ok"],
      ["deploy-api", "ok"],
      ["public-url", "ok"],
    ]);
    expect(requests).toHaveLength(2);
    expect(requests[0]).toEqual({ method: "GET", path: "/api/admin/frontend/status" });
    expect(requests[1].method).toBe("GET");
    expect(requests[1].path).toMatch(/^\/\?__deploy_verify=/);
    expect(requests.every((request) => request.method === "GET")).toBe(true);
    expect(JSON.stringify(result)).not.toContain("elevated-secret-token");
  });

  it("aggregates local, deploy API, and public URL failures", async () => {
    fs.rmSync(path.join(distDir, "index.html"));
    statusCode = 404;
    publicStatus = 503;
    const config = buildConfigFromArgs([
      "doctor",
      "--skip-build",
      "--server", serverUrl,
      "--token", "elevated-secret-token",
      "--dist", distDir,
      "--verify-attempts", "1",
      "--verify-interval-ms", "0",
    ]);

    const result = await runDoctor(config);

    expect(result.ok).toBe(false);
    expect(result.checks).toEqual(expect.arrayContaining([
      expect.objectContaining({ name: "dist", status: "failed" }),
      expect.objectContaining({ name: "deploy-api", status: "failed" }),
      expect.objectContaining({ name: "public-url", status: "failed" }),
    ]));
    expect(requests.every((request) => request.method === "GET")).toBe(true);
  });
});
