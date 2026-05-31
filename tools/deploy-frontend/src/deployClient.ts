import { apiRequest } from "./httpClient.js";
import { log, error } from "./logger.js";

export interface UploadResult {
  file_count: number;
  size_mb: number;
}

export interface StatusResult {
  file_count: number;
  total_size_mb: number;
  last_modified: string | null;
  files: string[];
}

/**
 * Upload a frontend dist directory as a tar.gz to the server.
 */
export async function uploadDist(
  server: string,
  tarData: Buffer,
  token: string,
): Promise<UploadResult> {
  log("upload", `${(tarData.length / 1024 / 1024).toFixed(1)} MB`);

  const boundary = "----DeployBoundary";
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

  const resp = await apiRequest(
    `${server}/api/debug/frontend/upload`,
    {
      method: "PUT",
      body,
      contentType: `multipart/form-data; boundary=${boundary}`,
      bearerToken: token,
    },
  );

  if (resp.status !== 200) {
    error("upload", `HTTP ${resp.status}`);
    throw new Error(
      `Upload failed: ${(resp.data as any)?.detail ?? resp.status}`,
    );
  }

  const data = resp.data as UploadResult;
  log("upload", `ok (${data.file_count} files, ${data.size_mb} MB)`);
  return data;
}

/**
 * Get the current frontend status from the server.
 */
export async function getFrontendStatus(
  server: string,
  token: string,
): Promise<StatusResult> {
  const resp = await apiRequest(
    `${server}/api/debug/frontend/status`,
    { bearerToken: token },
  );

  if (resp.status !== 200) {
    error("status", `HTTP ${resp.status}`);
    throw new Error(
      `Status check failed: ${(resp.data as any)?.detail ?? resp.status}`,
    );
  }

  const data = resp.data as StatusResult;
  log(
    "status",
    `file_count=${data.file_count}, size=${data.total_size_mb} MB, ` +
      `modified=${data.last_modified ?? "unknown"}`,
  );
  return data;
}
