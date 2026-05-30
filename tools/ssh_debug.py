#!/usr/bin/env python3
"""SSH key debug authentication CLI tool.

Usage:
  python ssh_debug.py                          # Get elevated JWT
  python ssh_debug.py /api/debug/data/state    # Call debug API endpoint
  python ssh_debug.py --terminal                # Connect WebSocket terminal

Environment:
  SSH_KEY_PATH  — Path to SSH private key (default: ~/.ssh/id_ed25519)
  SSH_SERVER    — Server URL (default: https://chat.stxload.icu)
"""
import argparse
import base64
import hashlib
import json
import logging
import os
import ssl
import sys
import urllib.request
from getpass import getpass
from pathlib import Path

from cryptography.hazmat.primitives.serialization import load_ssh_private_key, load_ssh_public_key

# Windows: force UTF-8 I/O so emoji & CJK survive print() / json.dumps()
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

logging.basicConfig(format="%(levelname)s: %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)


def get_server() -> str:
    return os.environ.get("SSH_SERVER", "https://chat.stxload.icu").rstrip("/")


def get_key_path() -> str:
    return os.environ.get("SSH_KEY_PATH", str(Path.home() / ".ssh" / "id_ed25519"))


def get_fingerprint(pub_key_path: str) -> str:
    """Compute SHA256 fingerprint from public key file."""
    pub_path = pub_key_path + ".pub"
    with open(pub_path, "r") as f:
        key_content = f.read().strip()
    parts = key_content.split()
    raw = base64.b64decode(parts[1])
    digest = hashlib.sha256(raw).digest()
    b64 = base64.b64encode(digest).rstrip(b"=").decode()
    return f"SHA256:{b64}"


def api_request(path: str, data: dict | None = None, token: str | None = None) -> dict:
    """Make an API request to the server."""
    server = get_server()
    url = f"{server}{path}"
    body = json.dumps(data).encode() if data else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, data=body, headers=headers)
    ctx = ssl.create_default_context()
    resp = urllib.request.urlopen(req, context=ctx)
    return json.loads(resp.read())


def do_ssh_auth() -> str:
    """Perform SSH key challenge-response auth. Returns elevated JWT."""
    key_path = get_key_path()
    fingerprint = get_fingerprint(key_path)

    # 1. Request challenge
    resp = api_request("/api/auth/ssh/challenge", {"fingerprint": fingerprint})
    challenge_b64 = resp["challenge"]
    challenge_bytes = base64.b64decode(challenge_b64)

    # 2. Sign challenge with private key
    password = os.environ.get("SSH_KEY_PASSWORD", "").encode()
    with open(key_path, "rb") as f:
        key_data = f.read()
    try:
        private_key = load_ssh_private_key(key_data, password=password)
    except Exception:
        if password:
            raise  # explicit password failed, don't retry
        try:
            pwd = getpass(f"SSH key passphrase ({key_path}): ")
            private_key = load_ssh_private_key(key_data, password=pwd.encode())
        except Exception:
            logger.error("Could not load private key. If the key is encrypted, set SSH_KEY_PASSWORD env var.")
            raise
    signature = private_key.sign(challenge_bytes)
    sig_b64 = base64.b64encode(signature).decode()

    # 3. Verify and get token
    resp = api_request("/api/auth/ssh/verify", {
        "fingerprint": fingerprint,
        "signature": sig_b64,
    })
    return resp["token"]


def main():
    parser = argparse.ArgumentParser(description="SSH key debug authentication CLI")
    parser.add_argument("path", nargs="?", help="Debug API path to call (e.g. /api/debug/data/state)")
    parser.add_argument("--token", "-t", help="Use existing elevated JWT instead of authenticating")
    parser.add_argument("--terminal", action="store_true", help="Connect WebSocket debug terminal")
    args = parser.parse_args()

    # Get or use token
    if args.token:
        token = args.token
    else:
        logger.info("Authenticating with SSH key: %s", get_key_path())
        try:
            token = do_ssh_auth()
        except Exception as e:
            logger.error("Authentication failed: %s", e)
            sys.exit(1)
        logger.info("Authenticated (elevated admin)")

    if args.terminal:
        # WebSocket terminal - interactive, user-facing output uses print
        try:
            import websocket
        except ImportError:
            logger.error("Install websocket-client: pip install websocket-client")
            sys.exit(1)

        server = get_server().replace("https://", "wss://").replace("http://", "ws://")
        ws_url = f"{server}/api/debug/terminal?token={token}"
        logger.info("Connecting to %s...", ws_url)

        ws = websocket.WebSocket()
        ws.connect(ws_url)

        # Print initial message
        msg = json.loads(ws.recv())
        print(msg.get("text", ""))

        while True:
            try:
                line = input("debug> ")
            except (EOFError, KeyboardInterrupt):
                break
            if not line:
                continue
            ws.send(json.dumps({"type": "exec", "code": line}))
            resp = json.loads(ws.recv())
            print(resp.get("text", ""), end="" if resp.get("text", "").endswith("\n") else "\n")

        ws.close()
    elif args.path:
        # REST API call
        path = args.path if args.path.startswith("/") else f"/api/debug/data/{args.path}"
        try:
            result = api_request(path, token=token)
            print(json.dumps(result, indent=2, ensure_ascii=False))
        except Exception as e:
            logger.error("API call failed: %s", e)
            sys.exit(1)
    else:
        # Just print the token
        print(token)


if __name__ == "__main__":
    main()
