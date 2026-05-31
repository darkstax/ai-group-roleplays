import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { log } from "./logger.js";
import { apiRequest } from "./httpClient.js";

/**
 * Perform SSH key challenge-response authentication to get an elevated admin JWT.
 *
 * Flow:
 * 1. Read SSH public key and compute fingerprint
 * 2. POST /api/auth/ssh/challenge → get challenge bytes
 * 3. Sign challenge with private key
 * 4. POST /api/auth/ssh/verify → get elevated JWT
 */
export async function authWithSshKey(
  server: string,
  keyPath: string,
  passphrase?: string,
  token?: string,
): Promise<string> {
  // If a token is provided directly, use it
  if (token) {
    log("auth", "using provided token");
    return token;
  }

  const resolvedKey = resolveKeyPath(keyPath);
  log("auth", `using SSH key: ${resolvedKey}`);

  // 1. Read public key and compute fingerprint
  const pubKey = readPublicKey(resolvedKey);
  const fingerprint = computeFingerprint(pubKey);

  // 2. Request challenge
  log("auth", "requesting challenge...");
  const challengeResp = await apiRequest(
    `${server}/api/auth/ssh/challenge`,
    {
      method: "POST",
      body: JSON.stringify({ fingerprint }),
      contentType: "application/json",
    },
  );

  if (challengeResp.status !== 200) {
    throw new Error(
      `SSH challenge failed: ${(challengeResp.data as any)?.detail ?? challengeResp.status}`,
    );
  }

  const challengeB64 = (challengeResp.data as any).challenge;
  if (!challengeB64) {
    throw new Error("No challenge in response");
  }

  // 3. Read private key and sign the challenge
  const privateKey = readPrivateKey(resolvedKey, passphrase);
  const challengeBytes = Buffer.from(challengeB64, "base64");
  const signature = crypto.sign(null, challengeBytes, privateKey);
  const sigB64 = signature.toString("base64");

  // 4. Verify and get token
  log("auth", "verifying signature...");
  const verifyResp = await apiRequest(
    `${server}/api/auth/ssh/verify`,
    {
      method: "POST",
      body: JSON.stringify({ fingerprint, signature: sigB64 }),
      contentType: "application/json",
    },
  );

  if (verifyResp.status !== 200) {
    throw new Error(
      `SSH verify failed: ${(verifyResp.data as any)?.detail ?? verifyResp.status}`,
    );
  }

  const jwt = (verifyResp.data as any).token;
  if (!jwt) {
    throw new Error("No token in verify response");
  }

  log("auth", "elevated admin token obtained");
  return jwt;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function resolveKeyPath(keyPath: string): string {
  if (keyPath.startsWith("~")) {
    const home = process.env.USERPROFILE ?? process.env.HOME ?? ".";
    return path.join(home, keyPath.slice(1));
  }
  return path.resolve(keyPath);
}

function readPublicKey(keyPath: string): string {
  const pubPath = keyPath + ".pub";
  if (!fs.existsSync(pubPath)) {
    throw new Error(`Public key not found: ${pubPath}`);
  }
  return fs.readFileSync(pubPath, "utf-8").trim();
}

function computeFingerprint(pubKeyContent: string): string {
  const parts = pubKeyContent.split(/\s+/);
  if (parts.length < 2 || !parts[0].startsWith("ssh-")) {
    throw new Error(`Invalid public key format in ${pubKeyContent.slice(0, 40)}...`);
  }
  const raw = Buffer.from(parts[1], "base64");
  const digest = crypto.createHash("sha256").update(raw).digest();
  return `SHA256:${digest.toString("base64").replace(/=/g, "")}`;
}

function readPrivateKey(keyPath: string, passphrase?: string): crypto.KeyObject {
  if (!fs.existsSync(keyPath)) {
    throw new Error(`Private key not found: ${keyPath}`);
  }
  const keyData = fs.readFileSync(keyPath, "utf-8");

  // Try to create private key. Node's crypto.createPrivateKey handles
  // both encrypted and unencrypted PEM keys (if passphrase provided).
  try {
    return crypto.createPrivateKey({
      key: keyData,
      format: "pem",
      passphrase,
    });
  } catch (e: any) {
    if (e.message?.includes("passphrase") && !passphrase) {
      throw new Error(
        `SSH key is encrypted. Provide a passphrase via --key-passphrase flag or SSH_KEY_PASSPHRASE env var.`,
      );
    }
    // Try OpenSSH format (Node.js supports it natively since v15)
    try {
      return crypto.createPrivateKey({
        key: keyData,
        format: "pem",
        type: "pkcs8",
        passphrase,
      });
    } catch {
      // Last attempt: try as-is (might be newer OpenSSH format)
      try {
        return crypto.createPrivateKey(keyData);
      } catch (e2: any) {
        throw new Error(`Failed to load private key: ${e2.message}`);
      }
    }
  }
}
