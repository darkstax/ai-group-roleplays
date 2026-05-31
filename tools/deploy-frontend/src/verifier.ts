import { apiRequest } from "./httpClient.js";
import { log, error } from "./logger.js";

/**
 * Simple HTTP health check against the deployed frontend.
 * Returns true if the status code matches the expected value.
 */
export async function verifyDeployment(
  url: string,
  expectStatus: number = 200,
): Promise<boolean> {
  log("verify", `checking ${url} (expect ${expectStatus})...`);

  try {
    const resp = await apiRequest(url, { method: "GET" });
    if (resp.status === expectStatus) {
      log("verify", `ok (${resp.status})`);
      return true;
    }
    error(
      "verify",
      `expected ${expectStatus}, got ${resp.status}`,
    );
    return false;
  } catch (e: any) {
    error("verify", e.message);
    return false;
  }
}
