import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import http from "node:http";

import { verifyDeployment } from "../src/verifier.js";

describe("verifyDeployment", () => {
  let server: http.Server;
  let serverUrl = "";
  let requests: string[] = [];
  let statuses: number[] = [];

  beforeEach(async () => {
    requests = [];
    statuses = [];
    vi.spyOn(console, "log").mockImplementation(() => {});
    vi.spyOn(console, "error").mockImplementation(() => {});
    server = http.createServer((request, response) => {
      requests.push(request.url || "/");
      response.statusCode = statuses.shift() ?? 503;
      response.end("status");
    });
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    const address = server.address();
    if (!address || typeof address === "string") throw new Error("test server did not bind");
    serverUrl = `http://127.0.0.1:${address.port}/health`;
  });

  afterEach(async () => {
    vi.restoreAllMocks();
    await new Promise<void>((resolve, reject) =>
      server.close((error) => error ? reject(error) : resolve()),
    );
  });

  it("retries with cache-busting URLs until the expected status is returned", async () => {
    statuses = [503, 503, 200];

    await expect(verifyDeployment(serverUrl, 200, { attempts: 3, intervalMs: 0 }))
      .resolves.toBe(true);

    expect(requests).toHaveLength(3);
    expect(requests.every((url) => url.startsWith("/health?__deploy_verify="))).toBe(true);
    expect(new Set(requests).size).toBe(3);
  });

  it("returns false after the configured number of attempts", async () => {
    statuses = [503, 503];

    await expect(verifyDeployment(serverUrl, 200, { attempts: 2, intervalMs: 0 }))
      .resolves.toBe(false);
    expect(requests).toHaveLength(2);
  });
});
