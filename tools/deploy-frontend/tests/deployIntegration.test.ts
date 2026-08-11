import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import fs from "node:fs";
import http, { type IncomingMessage } from "node:http";
import os from "node:os";
import path from "node:path";
import zlib from "node:zlib";
import { buildConfigFromArgs } from "../src/config.js";
import { runFullPipeline } from "../src/commands/full.js";
import { rollbackDeployment } from "../src/commands/rollback.js";
import { frontendReleaseId } from "../src/tarball.js";

type CapturedRequest = {
  method: string
  path: string
  headers: IncomingMessage["headers"]
  body: Buffer
}

function readTarEntries(tarGz: Buffer): Map<string, string> {
  const tar = zlib.gunzipSync(tarGz);
  const entries = new Map<string, string>();
  let offset = 0;
  while (offset + 512 <= tar.length) {
    const header = tar.subarray(offset, offset + 512);
    if (header.every((byte) => byte === 0)) break;
    const field = (start: number, length: number) =>
      header.subarray(start, start + length).toString("utf8").replace(/\0.*$/, "");
    const name = field(0, 100);
    const prefix = field(345, 155);
    const size = Number.parseInt(field(124, 12).trim() || "0", 8);
    const fullName = prefix ? `${prefix}/${name}` : name;
    const contentStart = offset + 512;
    entries.set(fullName, tar.subarray(contentStart, contentStart + size).toString("utf8"));
    offset = contentStart + Math.ceil(size / 512) * 512;
  }
  return entries;
}

function extractMultipartTar(request: CapturedRequest): Buffer {
  const contentType = String(request.headers["content-type"] || "");
  const boundary = /boundary=([^;]+)/.exec(contentType)?.[1];
  if (!boundary) throw new Error("multipart boundary missing");
  const headerEnd = request.body.indexOf(Buffer.from("\r\n\r\n"));
  const footer = Buffer.from(`\r\n--${boundary}--\r\n`);
  const footerStart = request.body.lastIndexOf(footer);
  if (headerEnd < 0 || footerStart < 0) throw new Error("invalid multipart body");
  return request.body.subarray(headerEnd + 4, footerStart);
}

function respondBusy(response: http.ServerResponse): void {
  response.statusCode = 409;
  response.setHeader("Content-Type", "application/json");
  response.setHeader("Retry-After", "0");
  response.end(JSON.stringify({
    detail: "Another frontend deployment operation is in progress",
  }));
}

describe("frontend deployment HTTP pipeline", () => {
  let server: http.Server;
  let serverUrl = "";
  let distDir = "";
  let tokenFile = "";
  let requests: CapturedRequest[] = [];
  let publicStatus = 200;
  let rollbackRestoresPublicUrl = false;
  let rollbackStatus = 200;
  let uploadReleaseId = "";
  let activeReleaseId = "";
  let busyUploads = 0;
  let busyStatuses = 0;
  let busyRollbacks = 0;

  beforeEach(async () => {
    requests = [];
    publicStatus = 200;
    rollbackRestoresPublicUrl = false;
    rollbackStatus = 200;
    distDir = fs.mkdtempSync(path.join(os.tmpdir(), "deploy-integration-"));
    fs.mkdirSync(path.join(distDir, "assets"));
    fs.writeFileSync(path.join(distDir, "index.html"), "<main>deployed</main>");
    fs.writeFileSync(path.join(distDir, "assets", "app.js"), "console.log('deployed')");
    uploadReleaseId = frontendReleaseId(distDir);
    activeReleaseId = uploadReleaseId;
    busyUploads = 0;
    busyStatuses = 0;
    busyRollbacks = 0;
    tokenFile = `${distDir}.token`;
    fs.writeFileSync(tokenFile, "elevated-secret-token\n", { mode: 0o600 });

    server = http.createServer((request, response) => {
      const chunks: Buffer[] = [];
      request.on("data", (chunk: Buffer) => chunks.push(chunk));
      request.on("end", () => {
        requests.push({
          method: request.method || "GET",
          path: request.url || "/",
          headers: request.headers,
          body: Buffer.concat(chunks),
        });
        if (request.url?.endsWith("/upload")) {
          if (busyUploads > 0) {
            busyUploads--;
            respondBusy(response);
            return;
          }
          response.setHeader("Content-Type", "application/json");
          response.end(JSON.stringify({
            file_count: 2,
            total_size_mb: 0.01,
            release_id: uploadReleaseId,
            rollback_available: true,
          }));
        } else if (request.url?.endsWith("/status")) {
          if (busyStatuses > 0) {
            busyStatuses--;
            respondBusy(response);
            return;
          }
          response.setHeader("Content-Type", "application/json");
          response.end(JSON.stringify({
            file_count: 2,
            total_size_mb: 0.01,
            last_modified: "2026-07-15T00:00:00Z",
            files: ["index.html", "assets/app.js"],
            release_id: activeReleaseId,
            rollback_available: true,
          }));
        } else if (request.url?.endsWith("/rollback")) {
          if (busyRollbacks > 0) {
            busyRollbacks--;
            respondBusy(response);
            return;
          }
          response.statusCode = rollbackStatus;
          response.setHeader("Content-Type", "application/json");
          if (rollbackStatus !== 200) {
            response.end(JSON.stringify({ detail: "rollback storage unavailable" }));
            return;
          }
          if (rollbackRestoresPublicUrl) publicStatus = 200;
          response.end(JSON.stringify({
            file_count: 2,
            total_size_mb: 0.01,
            last_modified: "2026-07-14T00:00:00Z",
            files: ["index.html", "assets/app.js"],
            release_id: `sha256:${"1".repeat(64)}`,
            rollback_available: true,
          }));
        } else {
          response.statusCode = publicStatus;
          response.setHeader("Content-Type", "text/html");
          response.end(publicStatus === 200 ? "<main>healthy</main>" : "unavailable");
        }
      });
    });
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    const address = server.address();
    if (!address || typeof address === "string") throw new Error("test server did not bind");
    serverUrl = `http://127.0.0.1:${address.port}`;
  });

  afterEach(async () => {
    vi.restoreAllMocks();
    fs.rmSync(distDir, { recursive: true, force: true });
    fs.rmSync(tokenFile, { force: true });
    await new Promise<void>((resolve, reject) =>
      server.close((error) => error ? reject(error) : resolve()),
    );
  });

  it("uploads, checks status, and rolls back without exposing the token", async () => {
    const logSpy = vi.spyOn(console, "log").mockImplementation(() => {});
    const errorSpy = vi.spyOn(console, "error").mockImplementation(() => {});
    const config = buildConfigFromArgs([
      "full",
      "--skip-build",
      "--server",
      serverUrl,
      "--token-file",
      tokenFile,
      "--dist",
      distDir,
      "--json",
    ]);

    await runFullPipeline(config);
    await rollbackDeployment(config);

    expect(requests.map((request) => `${request.method} ${request.path}`)).toEqual([
      "PUT /api/admin/frontend/upload",
      "GET /api/admin/frontend/status",
      "POST /api/admin/frontend/rollback",
    ]);
    expect(requests.every((request) =>
      request.headers.authorization === "Bearer elevated-secret-token",
    )).toBe(true);
    expect(requests[0].headers["content-type"]).toMatch(
      /^multipart\/form-data; boundary=----DeployBoundary[0-9a-f]{24}$/,
    );
    expect(Number(requests[0].headers["content-length"])).toBe(requests[0].body.length);

    const entries = readTarEntries(extractMultipartTar(requests[0]));
    expect(Object.fromEntries(entries)).toEqual({
      "assets/app.js": "console.log('deployed')",
      "index.html": "<main>deployed</main>",
    });
    const output = JSON.stringify([
      ...logSpy.mock.calls,
      ...errorSpy.mock.calls,
    ]);
    expect(output).not.toContain("elevated-secret-token");
  });

  it("retries upload, status, and rollback when the server reports deployment busy", async () => {
    vi.spyOn(console, "log").mockImplementation(() => {});
    vi.spyOn(console, "error").mockImplementation(() => {});
    busyUploads = 1;
    busyStatuses = 1;
    busyRollbacks = 1;
    const config = buildConfigFromArgs([
      "full",
      "--skip-build",
      "--server", serverUrl,
      "--token-file", tokenFile,
      "--dist", distDir,
      "--busy-attempts", "2",
      "--busy-interval-ms", "0",
    ]);

    await runFullPipeline(config);
    await rollbackDeployment(config);

    expect(requests.map((request) => `${request.method} ${request.path}`)).toEqual([
      "PUT /api/admin/frontend/upload",
      "PUT /api/admin/frontend/upload",
      "GET /api/admin/frontend/status",
      "GET /api/admin/frontend/status",
      "POST /api/admin/frontend/rollback",
      "POST /api/admin/frontend/rollback",
    ]);
  });

  it("stops after the configured number of deployment-busy attempts", async () => {
    vi.spyOn(console, "log").mockImplementation(() => {});
    vi.spyOn(console, "error").mockImplementation(() => {});
    busyStatuses = 3;
    const config = buildConfigFromArgs([
      "status",
      "--server", serverUrl,
      "--token-file", tokenFile,
      "--busy-attempts", "2",
      "--busy-interval-ms", "0",
    ]);
    const { showStatus } = await import("../src/commands/status.js");

    await expect(showStatus(config)).rejects.toThrow(
      "Status check failed: Another frontend deployment operation is in progress",
    );
    expect(requests.map((request) => `${request.method} ${request.path}`)).toEqual([
      "GET /api/admin/frontend/status",
      "GET /api/admin/frontend/status",
    ]);
  });

  it("automatically rolls back and verifies the previous frontend after public verification fails", async () => {
    const logSpy = vi.spyOn(console, "log").mockImplementation(() => {});
    vi.spyOn(console, "error").mockImplementation(() => {});
    publicStatus = 503;
    rollbackRestoresPublicUrl = true;
    const config = buildConfigFromArgs([
      "full",
      "--skip-build",
      "--server",
      serverUrl,
      "--token-file",
      tokenFile,
      "--dist",
      distDir,
      "--verify",
      "--verify-attempts",
      "2",
      "--verify-interval-ms",
      "0",
    ]);

    await expect(runFullPipeline(config)).rejects.toThrow(
      "Deployment verification failed; previous frontend restored",
    );

    const requestSummary = requests.map((request) => `${request.method} ${request.path}`);
    expect(requestSummary[0]).toBe("PUT /api/admin/frontend/upload");
    expect(requestSummary[1]).toBe("GET /api/admin/frontend/status");
    expect(requestSummary[2]).toMatch(/^GET \/\?__deploy_verify=/);
    expect(requestSummary[3]).toMatch(/^GET \/\?__deploy_verify=/);
    expect(requestSummary[4]).toBe("POST /api/admin/frontend/rollback");
    expect(requestSummary[5]).toMatch(/^GET \/\?__deploy_verify=/);
    expect(requestSummary).toHaveLength(6);
    expect(publicStatus).toBe(200);
    expect(JSON.stringify(logSpy.mock.calls)).not.toContain("[done] frontend deployed");
  });

  it("rolls back before public verification when the server reports a different release fingerprint", async () => {
    const logSpy = vi.spyOn(console, "log").mockImplementation(() => {});
    vi.spyOn(console, "error").mockImplementation(() => {});
    uploadReleaseId = `sha256:${"0".repeat(64)}`;
    const config = buildConfigFromArgs([
      "full",
      "--skip-build",
      "--server",
      serverUrl,
      "--token-file",
      tokenFile,
      "--dist",
      distDir,
      "--verify",
      "--verify-attempts",
      "1",
      "--verify-interval-ms",
      "0",
    ]);

    await expect(runFullPipeline(config)).rejects.toThrow(
      /Uploaded release fingerprint mismatch .* previous frontend restored/,
    );

    expect(requests.map((request) => `${request.method} ${request.path}`)).toEqual([
      "PUT /api/admin/frontend/upload",
      "POST /api/admin/frontend/rollback",
    ]);
    expect(JSON.stringify(logSpy.mock.calls)).not.toContain("[done] frontend deployed");
  });

  it("rolls back when the active status differs from the verified upload fingerprint", async () => {
    const logSpy = vi.spyOn(console, "log").mockImplementation(() => {});
    vi.spyOn(console, "error").mockImplementation(() => {});
    activeReleaseId = `sha256:${"2".repeat(64)}`;
    const config = buildConfigFromArgs([
      "deploy",
      "--server",
      serverUrl,
      "--token-file",
      tokenFile,
      "--dist",
      distDir,
    ]);

    const { deployFrontend } = await import("../src/commands/deploy.js");
    await expect(deployFrontend(config)).rejects.toThrow(
      /Active release fingerprint mismatch .* previous frontend restored/,
    );

    expect(requests.map((request) => `${request.method} ${request.path}`)).toEqual([
      "PUT /api/admin/frontend/upload",
      "GET /api/admin/frontend/status",
      "POST /api/admin/frontend/rollback",
    ]);
    expect(JSON.stringify(logSpy.mock.calls)).not.toContain("[done] frontend deployed");
  });

  it("reports both verification and rollback failures without claiming success", async () => {
    vi.spyOn(console, "log").mockImplementation(() => {});
    vi.spyOn(console, "error").mockImplementation(() => {});
    publicStatus = 503;
    rollbackStatus = 409;
    const config = buildConfigFromArgs([
      "full",
      "--skip-build",
      "--server",
      serverUrl,
      "--token-file",
      tokenFile,
      "--dist",
      distDir,
      "--verify",
      "--verify-attempts",
      "1",
      "--verify-interval-ms",
      "0",
    ]);

    await expect(runFullPipeline(config)).rejects.toThrow(
      "Deployment verification failed and automatic rollback failed: Rollback failed: rollback storage unavailable",
    );

    expect(requests.map((request) => `${request.method} ${request.path}`)).toEqual([
      "PUT /api/admin/frontend/upload",
      "GET /api/admin/frontend/status",
      expect.stringMatching(/^GET \/\?__deploy_verify=/),
      "POST /api/admin/frontend/rollback",
    ]);
  });
});
