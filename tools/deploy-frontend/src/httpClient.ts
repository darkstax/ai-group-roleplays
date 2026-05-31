import https from "node:https";
import http from "node:http";

export interface HttpResponse {
  status: number;
  data: unknown;
  headers: Record<string, string>;
}

/**
 * Make an HTTP request using Node's built-in modules.
 * Supports both http:// and https://, JSON auto-parse.
 */
export function apiRequest(
  urlStr: string,
  opts: {
    method?: string;
    body?: Buffer | string;
    contentType?: string;
    bearerToken?: string;
  } = {},
): Promise<HttpResponse> {
  const url = new URL(urlStr);
  const isHttps = url.protocol === "https:";
  const transport = isHttps ? https : http;

  const headers: Record<string, string> = {};
  if (opts.contentType) {
    headers["Content-Type"] = opts.contentType;
  }
  if (opts.bearerToken) {
    headers["Authorization"] = `Bearer ${opts.bearerToken}`;
  }

  const body = opts.body
    ? typeof opts.body === "string"
      ? Buffer.from(opts.body)
      : opts.body
    : undefined;

  if (body) {
    headers["Content-Length"] = String(body.length);
  }

  const options: https.RequestOptions = {
    hostname: url.hostname,
    port: url.port || (isHttps ? 443 : 80),
    path: url.pathname + url.search,
    method: opts.method ?? "GET",
    headers,
    rejectUnauthorized: false, // allow self-signed certs in dev
  };

  return new Promise((resolve, reject) => {
    const req = transport.request(options, (res) => {
      const chunks: Buffer[] = [];
      res.on("data", (chunk: Buffer) => chunks.push(chunk));
      res.on("end", () => {
        const raw = Buffer.concat(chunks).toString("utf-8");
        let data: unknown = raw;
        const ct = (res.headers["content-type"] ?? "").toLowerCase();
        if (ct.includes("application/json")) {
          try {
            data = JSON.parse(raw);
          } catch {
            // keep as string
          }
        }
        resolve({
          status: res.statusCode ?? 500,
          data,
          headers: res.headers as Record<string, string>,
        });
      });
    });

    req.on("error", reject);
    req.setTimeout(30_000, () => {
      req.destroy(new Error("Request timeout"));
    });

    if (body) req.write(body);
    req.end();
  });
}

/** Shorthand: GET */
export function get(url: string, token?: string): Promise<HttpResponse> {
  return apiRequest(url, { bearerToken: token });
}

/** Shorthand: POST with JSON body */
export function post(
  url: string,
  body: unknown,
  token?: string,
): Promise<HttpResponse> {
  return apiRequest(url, {
    method: "POST",
    body: JSON.stringify(body),
    contentType: "application/json",
    bearerToken: token,
  });
}

/** Shorthand: PUT with raw body */
export function put(
  url: string,
  body: Buffer | string,
  contentType: string,
  token?: string,
): Promise<HttpResponse> {
  return apiRequest(url, {
    method: "PUT",
    body,
    contentType,
    bearerToken: token,
  });
}
