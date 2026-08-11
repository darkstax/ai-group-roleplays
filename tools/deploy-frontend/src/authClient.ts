import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { execFileSync } from "node:child_process";
import os from "node:os";
import { log } from "./logger.js";
import { apiRequest } from "./httpClient.js";

export async function authWithSshKey(
  server: string,
  keyPath: string,
  passphrase?: string,
  token?: string,
): Promise<string> {
  if (token) {
    log("auth", "using provided token");
    return token;
  }

  const resolvedKey = resolveKeyPath(keyPath);
  log("auth", `using SSH key: ${resolvedKey}`);

  const pubKey = readPublicKey(resolvedKey);
  const fingerprint = computeFingerprint(pubKey);

  log("auth", "requesting challenge...");
  const challengeResp = await apiRequest(
    `${server}/api/auth/ssh/challenge`,
    { method: "POST", body: JSON.stringify({ fingerprint }), contentType: "application/json" },
  );
  if (challengeResp.status !== 200) {
    throw new Error(`SSH challenge failed: ${(challengeResp.data as any)?.detail ?? challengeResp.status}`);
  }

  const challengeB64 = (challengeResp.data as any).challenge;
  if (!challengeB64) throw new Error("No challenge in response");

  const sigB64 = signChallenge(resolvedKey, challengeB64, passphrase);

  log("auth", "verifying signature...");
  const verifyResp = await apiRequest(
    `${server}/api/auth/ssh/verify`,
    { method: "POST", body: JSON.stringify({ fingerprint, signature: sigB64 }), contentType: "application/json" },
  );
  if (verifyResp.status !== 200) {
    throw new Error(`SSH verify failed: ${(verifyResp.data as any)?.detail ?? verifyResp.status}`);
  }

  const jwt = (verifyResp.data as any).token;
  if (!jwt) throw new Error("No token in verify response");

  log("auth", "elevated admin token obtained");
  return jwt;
}

// ---------------------------------------------------------------------------
function resolveKeyPath(kp: string): string {
  if (kp.startsWith("~")) {
    const home = process.env.USERPROFILE ?? process.env.HOME ?? ".";
    return path.join(home, kp.slice(1));
  }
  return path.resolve(kp);
}

function readPublicKey(keyPath: string): string {
  const pub = keyPath + ".pub";
  if (!fs.existsSync(pub)) throw new Error(`Public key not found: ${pub}`);
  return fs.readFileSync(pub, "utf-8").trim();
}

function computeFingerprint(content: string): string {
  const parts = content.split(/\s+/);
  if (parts.length < 2 || !parts[0].startsWith("ssh-")) throw new Error("Invalid public key format");
  const raw = Buffer.from(parts[1], "base64");
  return `SHA256:${crypto.createHash("sha256").update(raw).digest().toString("base64").replace(/=/g, "")}`;
}

function signChallenge(keyPath: string, challengeB64: string, passphrase?: string): string {
  const keyData = fs.readFileSync(keyPath, "utf-8");

  // Node native crypto (handles PEM, PKCS8, and OpenSSH on Node 18+)
  try {
    const pk = crypto.createPrivateKey({ key: keyData, passphrase });
    return crypto.sign(null, Buffer.from(challengeB64, "base64"), pk).toString("base64");
  } catch {}

  // Fallback: sign via system ssh-keygen (handles all key formats)
  // Raw Ed25519 signature = 64 bytes, RSA = PKCS1v15+SHA256
  const tmpDir = path.join(os.tmpdir(), "df-cache");
  fs.mkdirSync(tmpDir, { recursive: true });
  const chalFile = path.join(tmpDir, `chal-${Date.now()}.bin`);
  try {
    fs.writeFileSync(chalFile, Buffer.from(challengeB64, "base64"));
    const args = [
      "-Y", "sign",
      "-f", keyPath,
      "-n", "api",
      chalFile,
    ];
    const sshKeygen = process.platform === "win32" ? "ssh-keygen.exe" : "ssh-keygen";
    execFileSync(sshKeygen, args, {
      stdio: "pipe",
      timeout: 15_000,
    });
    // ssh-keygen produces <challenge-file>.sig as an SSH-SIGN wrapper
    const sigFile = chalFile + ".sig";
    if (!fs.existsSync(sigFile)) {
      throw new Error("ssh-keygen did not produce a signature file");
    }
    // ssh-keygen writes an ASCII-armored SSHSIG file; the API transports its binary form.
    return readSshsigFile(sigFile).toString("base64");
  } finally {
    for (const f of [chalFile, chalFile + ".sig"]) {
      try { fs.unlinkSync(f); } catch {}
    }
  }
}

function readSshsigFile(sigFile: string): Buffer {
  const content = fs.readFileSync(sigFile);
  if (content.subarray(0, 6).toString("ascii") === "SSHSIG") {
    return content;
  }
  const text = content.toString("ascii");
  const match = text.match(
    /-----BEGIN SSH SIGNATURE-----\s+([A-Za-z0-9+/=\s]+)-----END SSH SIGNATURE-----/,
  );
  if (!match) throw new Error("ssh-keygen produced an invalid SSHSIG file");
  const decoded = Buffer.from(match[1].replace(/\s+/g, ""), "base64");
  if (decoded.subarray(0, 6).toString("ascii") !== "SSHSIG") {
    throw new Error("ssh-keygen signature is missing the SSHSIG header");
  }
  return decoded;
}
