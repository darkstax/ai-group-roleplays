/**
 * Minimal tar.gz creator using only Node.js built-ins (zlib + fs).
 * No external dependencies required for SEA packaging.
 */
import zlib from "node:zlib";
import fs from "node:fs";
import path from "node:path";

function pad(n: number | string, width: number): string {
  return String(n).padStart(width, "0");
}

/**
 * Create a POSIX tar header block (512 bytes).
 * Supports regular files only. Name is limited to 100 chars.
 */
function tarHeader(name: string, size: number): Buffer {
  const buf = Buffer.alloc(512, 0);
  // name (100 bytes)
  Buffer.from(name).copy(buf, 0, 0, Math.min(name.length, 100));
  // mode (8 bytes) — 0644
  Buffer.from("0000644\0").copy(buf, 100);
  // uid (8 bytes)
  Buffer.from("0000000\0").copy(buf, 108);
  // gid (8 bytes)
  Buffer.from("0000000\0").copy(buf, 116);
  // size (12 bytes) — octal
  Buffer.from(pad(size.toString(8), 11) + "\0").copy(buf, 124);
  // mtime (12 bytes) — octal
  Buffer.from(pad(Math.floor(Date.now() / 1000).toString(8), 11) + "\0").copy(buf, 136);
  // typeflag — '0' for regular file
  buf[156] = 0x30;
  // checksum (8 bytes) — compute later
  // Fill with spaces, compute, then write
  Buffer.from("        ").copy(buf, 148);
  let checksum = 0;
  for (let i = 0; i < 512; i++) checksum += buf[i];
  Buffer.from(pad(checksum.toString(8), 6) + "\0 ").copy(buf, 148);
  return buf;
}

function tarEnd(): Buffer {
  return Buffer.alloc(1024, 0);
}

function align512(size: number): number {
  return Math.ceil(size / 512) * 512;
}

/**
 * Create a tar.gz Buffer from a directory and file list.
 *
 * @param dir    — root directory (files are relative to this)
 * @param files  — relative file paths
 */
export async function createTarGz(dir: string, files: string[]): Promise<Buffer> {
  const chunks: Buffer[] = [];

  for (const file of files.sort()) {
    const fullPath = path.join(dir, file);
    const content = fs.readFileSync(fullPath);
    const unixName = file.replace(/\\/g, "/");

    // Tar header
    chunks.push(tarHeader(unixName, content.length));
    // File content
    chunks.push(content);
    // Zero-pad to 512-byte boundary
    const padding = align512(content.length) - content.length;
    if (padding > 0) chunks.push(Buffer.alloc(padding, 0));
  }

  // Two zero-blocks to mark end of archive
  chunks.push(tarEnd());

  const raw = Buffer.concat(chunks);

  return new Promise((resolve, reject) => {
    zlib.gzip(raw, (err, result) => {
      if (err) reject(err);
      else resolve(result);
    });
  });
}
