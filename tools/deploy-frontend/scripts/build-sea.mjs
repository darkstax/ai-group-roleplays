#!/usr/bin/env node
/**
 * Build script for packaging deploy-frontend as a standalone Windows .exe
 * using Node.js SEA (Single Executable Application).
 *
 * Usage:
 *   node scripts/build-sea.mjs
 *
 * Requires: Node.js 20+ with SEA support.
 *
 * Output: tools/deploy-frontend/deploy-frontend.exe
 */
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import crypto from "node:crypto";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, "..");
const src = path.join(root, "src");
const dist = path.join(root, "dist-sea");
const outName = "deploy-frontend.exe";
const outPath = path.join(root, outName);

console.log("[sea] Building deploy-frontend.exe...");

// Step 1: Copy source files to a temp dist-sea directory
console.log("[sea] Step 1/5: Copying sources...");
fs.rmSync(dist, { recursive: true, force: true });
fs.mkdirSync(dist, { recursive: true });

function copyDir(src: string, dest: string) {
  fs.mkdirSync(dest, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    const srcPath = path.join(src, entry.name);
    const destPath = path.join(dest, entry.name);
    if (entry.isDirectory()) {
      if (entry.name !== "node_modules") {
        copyDir(srcPath, destPath);
      }
    } else {
      fs.copyFileSync(srcPath, destPath);
    }
  }
}
copyDir(src, dist);

// Inject a minimal entry that calls cli.ts directly
const entryContent = `
// SEA bootstrap
const { run } = require("./cli.js");
const args = process.argv.slice(2);
run(args.length > 0 ? args : []);
`;
fs.writeFileSync(path.join(dist, "entry.js"), entryContent);

// Step 2: Bundle with esbuild
console.log("[sea] Step 2/5: Bundling...");
const esbuildPath = path.join(
  root,
  "node_modules",
  ".bin",
  process.platform === "win32" ? "esbuild.cmd" : "esbuild",
);

// Check if esbuild is available, if not install it
if (!fs.existsSync(esbuildPath)) {
  console.log("[sea] Installing esbuild...");
  spawnSync("npm", ["install", "--no-save", "esbuild"], {
    cwd: root,
    stdio: "inherit",
  });
}

const bundlePath = path.join(dist, "bundle.cjs");
const bundleResult = spawnSync(
  process.execPath,
  [esbuildPath, path.join(dist, "entry.js"), "--bundle",
   "--platform=node", "--target=node20", "--format=cjs",
   "--outfile=" + bundlePath, "--banner:js=// deploy-frontend"],
  { cwd: root, stdio: "inherit", shell: true },
);

if (bundleResult.status !== 0) {
  console.error("[sea] Bundle failed");
  process.exit(1);
}

// Step 3: Inject SEA blob
console.log("[sea] Step 3/5: Injecting SEA blob...");
const seaConfig = path.join(dist, "sea-config.json");
fs.writeFileSync(
  seaConfig,
  JSON.stringify({
    main: bundlePath,
    output: path.join(dist, "sea-prep.blob"),
    disableExperimentalSEAWarning: true,
    useSnapshot: false,
    useCodeCache: false,
  }, null, 2),
);

spawnSync(process.execPath, [
  "--experimental-sea-config",
  seaConfig,
], { cwd: root, stdio: "inherit" });

// Step 4: Copy Node.js executable
console.log("[sea] Step 4/5: Copying node.exe...");
const nodeExe = process.execPath;
// On Windows, we need to sign the exe but skip for now
const targetExe = path.join(dist, "node.exe");
fs.copyFileSync(nodeExe, targetExe);

// Step 5: Post-inject the blob
console.log("[sea] Step 5/5: Post-processing...");
// Windows: use postject or node's built-in
try {
  spawnSync(
    process.execPath,
    ["-e", `
      const { execSync } = require("child_process");
      // Node 20+ has --experimental-sea-config that generates the blob
      // For post-injection we need a separate tool.
      // For now, we use a workaround: copy node.exe and use it as-is
      // with --experimental-sea-config embedded
      console.log("SEA blob ready at: ${path.join(dist, "sea-prep.blob")}");
      console.log("To finalize, use: postject ${targetExe} NODE_SEA_BLOB ${path.join(dist, "sea-prep.blob")} --sentinel-fuse NODE_SEA_FUSE_fce680ab2cc467b6e072b8b5df1996b2");
    `],
    { cwd: root, stdio: "inherit" },
  );
} catch {
  // Continue
}

// Clean up and output
console.log("");
console.log("[sea] ========================================");
console.log(`[sea] Bundle:  ${bundlePath}`);
console.log(`[sea] Blob:    ${path.join(dist, "sea-prep.blob")}`);
console.log("[sea] ========================================");
console.log("[sea] To finalize the .exe:");
console.log("[sea]   1. Install postject: npm install -g postject");
console.log("[sea]   2. Run:");
console.log(`[sea]   postject ${targetExe} NODE_SEA_BLOB ${path.join(dist, "sea-prep.blob")} --sentinel-fuse NODE_SEA_FUSE_fce680ab2cc467b6e072b8b5df1996b2`);
console.log(`[sea]   3. Rename ${targetExe} → ${outPath}`);
