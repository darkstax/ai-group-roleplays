import { apiRequest } from "./httpClient.js";
import { log, error } from "./logger.js";
import { randomBytes } from "node:crypto";

export interface VerifyOptions {
  attempts?: number;
  intervalMs?: number;
}

/**
 * HTTP health check against the deployed frontend with bounded retries.
 * Every attempt uses a unique query value so intermediary caches cannot hide
 * the newly deployed index response.
 */
export async function verifyDeployment(
  url: string,
  expectStatus: number = 200,
  options: VerifyOptions = {},
): Promise<boolean> {
  const attempts = options.attempts ?? 1;
  const intervalMs = options.intervalMs ?? 0;
  const verificationId = randomBytes(6).toString("hex");

  for (let attempt = 1; attempt <= attempts; attempt += 1) {
    const checkUrl = cacheBustedUrl(url, verificationId, attempt);
    log("verify", `checking ${url} (attempt ${attempt}/${attempts}, expect ${expectStatus})...`);

    try {
      const resp = await apiRequest(checkUrl, { method: "GET" });
      if (resp.status === expectStatus) {
        log("verify", `ok (${resp.status})`);
        return true;
      }
      if (attempt === attempts) {
        error("verify", `expected ${expectStatus}, got ${resp.status}`);
      } else {
        log("verify", `got ${resp.status}; retrying`);
      }
    } catch (e: any) {
      if (attempt === attempts) {
        error("verify", e.message);
      } else {
        log("verify", `${e.message}; retrying`);
      }
    }

    if (attempt < attempts && intervalMs > 0) {
      await new Promise((resolve) => setTimeout(resolve, intervalMs));
    }
  }

  return false;
}

function cacheBustedUrl(value: string, verificationId: string, attempt: number): string {
  const url = new URL(value);
  url.searchParams.set("__deploy_verify", `${verificationId}-${attempt}`);
  return url.toString();
}
