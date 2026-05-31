#!/usr/bin/env python3
"""Frontend hot-deploy CLI - uses SSH key auth to push frontend to server.

Usage:
  python frontend_deploy.py status
  python frontend_deploy.py put assets/index-abc123.css
  python frontend_deploy.py deploy --dist ./frontend/dist
"""
import argparse
import base64
import hashlib
import json
import logging
import os
import ssl
import sys
import tarfile
import urllib.request
import urllib.error
from getpass import getpass
from io import BytesIO
from pathlib import Path

from cryptography.hazmat.primitives.serialization import load_ssh_private_key

# Windows: force UTF-8 I/O
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

logging.basicConfig(format="%(levelname)s: %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)


def get_server() -> str:
    return os.environ.get("SSH_SERVER", "https://chat.stxload.icu").rstrip("/")


def get_key_path() -> str:
    return os.environ.get("SSH_KEY_PATH", str(Path.home() / ".ssh" / "id_ed25519"))


def get_fingerprint(pub_path: str) -> str:
    with open(pub_path + ".pub") as f:
        kc = f.read().strip()
    parts = kc.split()
    if len(parts) >= 2 and parts[0].startswith("ssh-"):
        raw = base64.b64decode(parts[1])
        return f"SHA256:{base64.b64encode(hashlib.sha256(raw).digest()).rstrip(b'=').decode()}"
    return ""


def api_request(path: str, data=None, token=None, method="GET",
                body_bytes=None, content_type=None):
    url = f"{get_server()}{path}"
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if content_type:
        headers["Content-Type"] = content_type
    body = body_bytes if body_bytes else (json.dumps(data).encode() if data else None)
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        resp = urllib.request.urlopen(req, context=ssl.create_default_context())
        ct = resp.headers.get("Content-Type", "")
        content = resp.read()
        return json.loads(content) if "application/json" in ct else content
    except urllib.error.HTTPError as e:
        err_body = e.read().decode(errors="ignore")[:200]
        logger.error("HTTP %d: %s", e.code, err_body)
        sys.exit(1)


def do_ssh_auth() -> str:
    kp = get_key_path()
    fp = get_fingerprint(kp)
    resp = api_request("/api/auth/ssh/challenge", {"fingerprint": fp})
    cb = base64.b64decode(resp["challenge"])
    pw = os.environ.get("SSH_KEY_PASSWORD", "").encode()
    with open(kp, "rb") as f:
        kd = f.read()
    try:
        pk = load_ssh_private_key(kd, password=pw)
    except Exception:
        if pw:
            raise
        pk = load_ssh_private_key(kd, password=getpass(f"SSH passphrase ({kp}): ").encode())
    sig = base64.b64encode(pk.sign(cb)).decode()
    return api_request("/api/auth/ssh/verify", {"fingerprint": fp, "signature": sig})["token"]


def cmd_status(token: str):
    result = api_request("/api/debug/frontend/status", token=token)
    print(json.dumps(result, indent=2, ensure_ascii=False))


def cmd_put(token: str, filepath: str):
    from urllib.parse import quote
    lp = Path(filepath)
    if not lp.exists():
        logger.error("Not found: %s", filepath)
        sys.exit(1)
    data = lp.read_bytes()
    pp = filepath.replace("\\", "/")
    url = f"{get_server()}/api/debug/frontend/file?path={quote(pp)}"
    r = urllib.request.Request(url, data=data, method="PUT")
    r.add_header("Authorization", f"Bearer {token}")
    r.add_header("Content-Type", "application/octet-stream")
    try:
        resp = json.loads(urllib.request.urlopen(r, context=ssl.create_default_context()).read())
        logger.info("Uploaded: %s (%d bytes)", resp["path"], resp["size"])
    except urllib.error.HTTPError as e:
        logger.error("HTTP %d: %s", e.code, e.read().decode(errors="ignore")[:300])
        sys.exit(1)


def cmd_deploy(token: str, dist_dir: str):
    dist = Path(dist_dir)
    if not dist.exists() or not (dist / "index.html").exists():
        logger.error("dist must contain index.html")
        sys.exit(1)
    buf = BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for f in sorted(dist.rglob("*")):
            if f.is_file():
                tar.add(str(f), str(f.relative_to(dist)).replace("\\", "/"))
    data = buf.getvalue()
    boundary = "----DeployBoundary"
    body = (
        f"--{boundary}\r\n"
        f"Content-Disposition: form-data; name=\"file\"; filename=\"frontend.tar.gz\"\r\n"
        f"Content-Type: application/gzip\r\n\r\n".encode()
        + data
        + f"\r\n--{boundary}--\r\n".encode()
    )
    r = urllib.request.Request(
        f"{get_server()}/api/debug/frontend/upload",
        data=body,
        method="PUT",
    )
    r.add_header("Authorization", f"Bearer {token}")
    r.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    try:
        resp = json.loads(urllib.request.urlopen(r, context=ssl.create_default_context()).read())
        logger.info("Deployed: %d files (%.1f MB)", resp["file_count"], resp["size_mb"])
    except urllib.error.HTTPError as e:
        logger.error("HTTP %d: %s", e.code, e.read().decode(errors="ignore")[:300])
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Frontend hot-deploy CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    put_p = sub.add_parser("put")
    put_p.add_argument("path")
    deploy_p = sub.add_parser("deploy")
    deploy_p.add_argument("--dist", required=True)
    parser.add_argument("--token", "-t")
    args = parser.parse_args()

    if args.token:
        token = args.token
    else:
        logger.info("Authenticating with SSH key: %s", get_key_path())
        try:
            token = do_ssh_auth()
        except Exception as e:
            logger.error("Auth failed: %s", e)
            sys.exit(1)
        logger.info("Authenticated (elevated admin)")

    if args.cmd == "status":
        cmd_status(token)
    elif args.cmd == "put":
        cmd_put(token, args.path)
    elif args.cmd == "deploy":
        cmd_deploy(token, args.dist)


if __name__ == "__main__":
    main()
