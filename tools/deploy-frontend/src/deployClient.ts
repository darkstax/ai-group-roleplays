import { apiRequest } from "./httpClient.js";
import { log, error } from "./logger.js";
import { randomBytes } from "node:crypto";
import type { HttpResponse } from "./httpClient.js";

export interface UploadResult {
  file_count: number;
  total_size_mb: number;
  release_id: string;
  rollback_available: boolean;
}

export interface StatusResult {
  file_count: number;
  total_size_mb: number;
  last_modified: string | null;
  files: string[];
  release_id: string | null;
  rollback_available?: boolean;
}

const DEFAULT_API_PREFIX = "/api/admin/frontend";

export interface BusyRetryOptions {
  attempts?: number;
  intervalMs?: number;
}

/**
 * Upload a frontend dist directory as a tar.gz to the server.
 */
export async function uploadDist(
  server: string,
  tarData: Buffer,
  token: string,
  apiPrefix = DEFAULT_API_PREFIX,
  retryOptions: BusyRetryOptions = {},
): Promise<UploadResult> {
  log("upload", `${(tarData.length / 1024 / 1024).toFixed(1)} MB`);

  const boundary = `----DeployBoundary${randomBytes(12).toString("hex")}`;
  const header =
    `--${boundary}\r\n` +
    `Content-Disposition: form-data; name="file"; filename="frontend.tar.gz"\r\n` +
    `Content-Type: application/gzip\r\n\r\n`;

  const footer = `\r\n--${boundary}--\r\n`;
  const body = Buffer.concat([
    Buffer.from(header),
    tarData,
    Buffer.from(footer),
  ]);

  const resp = await requestWithBusyRetry(
    "upload",
    () => apiRequest(`${server.replace(/\/+$/, "")}${apiPrefix}/upload`, {
      method: "PUT",
      body,
      contentType: `multipart/form-data; boundary=${boundary}`,
      bearerToken: token,
    }),
    retryOptions,
  );

  if (resp.status !== 200) {
    error("upload", `HTTP ${resp.status}`);
    throw new Error(apiError("Upload", resp.status, resp.data));
  }

  const data = resp.data as UploadResult;
  log(
    "upload",
    `ok (${data.file_count} files, ${data.total_size_mb} MB, release ${data.release_id})`,
  );
  return data;
}

/**
 * Get the current frontend status from the server.
 */
export async function getFrontendStatus(
  server: string,
  token: string,
  apiPrefix = DEFAULT_API_PREFIX,
  retryOptions: BusyRetryOptions = {},
): Promise<StatusResult> {
  const resp = await requestWithBusyRetry(
    "status",
    () => apiRequest(
      `${server.replace(/\/+$/, "")}${apiPrefix}/status`,
      { bearerToken: token },
    ),
    retryOptions,
  );

  if (resp.status !== 200) {
    error("status", `HTTP ${resp.status}`);
    throw new Error(apiError("Status check", resp.status, resp.data));
  }

  const data = resp.data as StatusResult;
  log(
    "status",
    `file_count=${data.file_count}, size=${data.total_size_mb} MB, ` +
      `modified=${data.last_modified ?? "unknown"}, release=${data.release_id ?? "unknown"}`,
  );
  return data;
}

export async function rollbackFrontend(
  server: string,
  token: string,
  apiPrefix = DEFAULT_API_PREFIX,
  retryOptions: BusyRetryOptions = {},
): Promise<StatusResult> {
  const resp = await requestWithBusyRetry(
    "rollback",
    () => apiRequest(
      `${server.replace(/\/+$/, "")}${apiPrefix}/rollback`,
      { method: "POST", bearerToken: token },
    ),
    retryOptions,
  );
  if (resp.status !== 200) {
    throw new Error(apiError("Rollback", resp.status, resp.data));
  }
  return resp.data as StatusResult;
}

async function requestWithBusyRetry(
  area: string,
  request: () => Promise<HttpResponse>,
  options: BusyRetryOptions,
): Promise<HttpResponse> {
  const attempts = options.attempts ?? 1;
  const fallbackIntervalMs = options.intervalMs ?? 1000;

  for (let attempt = 1; attempt <= attempts; attempt += 1) {
    const response = await request();
    if (!isDeploymentBusy(response) || attempt === attempts) {
      return response;
    }

    const delayMs = retryAfterMs(response.headers["retry-after"]) ?? fallbackIntervalMs;
    log(area, `deployment busy; retrying (${attempt + 1}/${attempts}) in ${delayMs} ms`);
    if (delayMs > 0) {
      await new Promise((resolve) => setTimeout(resolve, delayMs));
    }
  }

  throw new Error("unreachable deployment retry state");
}

function isDeploymentBusy(response: HttpResponse): boolean {
  if (response.status !== 409) return false;
  const detail = String((response.data as any)?.detail ?? "").toLowerCase();
  return response.headers["retry-after"] !== undefined
    || detail.includes("deployment operation is in progress");
}

function retryAfterMs(value: string | undefined): number | undefined {
  if (!value) return undefined;
  const seconds = Number(value);
  if (Number.isFinite(seconds) && seconds >= 0) {
    return Math.min(seconds * 1000, 60_000);
  }
  const date = Date.parse(value);
  if (Number.isNaN(date)) return undefined;
  return Math.min(Math.max(0, date - Date.now()), 60_000);
}

function apiError(action: string, status: number, data: unknown): string {
  if (status === 404) {
    return `${action} failed: frontend deploy API is disabled or unavailable. Set ENABLE_FRONTEND_DEPLOY_API=true on the server.`;
  }
  return `${action} failed: ${(data as any)?.detail ?? `HTTP ${status}`}`;
}
