#!/usr/bin/env python3
"""Build and exercise the production container's frontend deployment lifecycle."""

from __future__ import annotations

import argparse
import io
import json
import subprocess
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PREFIX = "codex-ai-group-smoke"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build and smoke-test container hot deploy, rollback, and recovery."
    )
    parser.add_argument("--image", default="ai-group-roleplays:container-smoke")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--keep", action="store_true", help="Keep failed test resources")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--json", action="store_true")
    return parser


def resource_names() -> tuple[str, str, str]:
    suffix = uuid.uuid4().hex[:10]
    return (
        f"{PREFIX}-{suffix}",
        f"{PREFIX}-data-{suffix}",
        f"{PREFIX}-frontend-{suffix}",
    )


def run(
    *args: str,
    check: bool = True,
    capture: bool = True,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", *args],
        cwd=ROOT,
        check=check,
        text=True,
        capture_output=capture,
    )


def request(url: str, timeout: float) -> tuple[int, dict[str, str], bytes]:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.status, dict(response.headers.items()), response.read()


def wait_for_root(base_url: str, timeout: float) -> tuple[int, dict[str, str], bytes]:
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            status, headers, body = request(f"{base_url}/", 2.0)
            if status == 200:
                return status, headers, body
        except (OSError, urllib.error.URLError) as exc:
            last_error = exc
        time.sleep(0.5)
    raise RuntimeError(f"container did not become ready: {last_error}")


def mapped_port(container: str) -> int:
    output = run("port", container, "8000/tcp").stdout.strip().splitlines()[0]
    try:
        return int(output.rsplit(":", 1)[1])
    except (IndexError, ValueError) as exc:
        raise RuntimeError(f"cannot parse mapped port: {output}") from exc


def make_archive(path: Path) -> None:
    entries = {
        "index.html": b"<main>container-hot-release</main>",
        "assets/smoke.js": b"container-hot",
    }
    with tarfile.open(path, "w:gz") as archive:
        for name, content in entries.items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    container, data_volume, frontend_volume = resource_names()
    results: dict[str, object] = {
        "image": args.image,
        "container": container,
        "checks": [],
    }
    checks = results["checks"]
    assert isinstance(checks, list)
    succeeded = False

    try:
        run("info")
        checks.append("docker-engine")
        if not args.skip_build:
            run(
                "build",
                "--pull=false",
                "-t",
                args.image,
                "-f",
                "Dockerfile",
                ".",
                capture=args.json,
            )
        checks.append("image-build")

        run("volume", "create", data_volume)
        run("volume", "create", frontend_volume)
        run(
            "run",
            "-d",
            "--name",
            container,
            "-p",
            "127.0.0.1::8000",
            "-v",
            f"{data_volume}:/app/data",
            "-v",
            f"{frontend_volume}:/app/frontend",
            "-e",
            "ENVIRONMENT=production",
            "-e",
            "SECRET_KEY=container-smoke-secret-key-0123456789-abcdefghijklmnopqrstuvwxyz",
            "-e",
            "ADMIN_MASTER_KEY=container-smoke-admin-master-key",
            "-e",
            "FIRST_ADMIN_TOKEN=container-smoke-first-admin-token",
            "-e",
            "PUBLIC_ORIGIN=http://127.0.0.1",
            "-e",
            "WEBAUTHN_RP_ID=127.0.0.1",
            "-e",
            "ENABLE_FRONTEND_DEPLOY_API=true",
            "-e",
            "FRONTEND_DIST=/app/frontend/dist",
            args.image,
        )
        port = mapped_port(container)
        base_url = f"http://127.0.0.1:{port}"
        _, headers, original = wait_for_root(base_url, args.timeout)
        if b"<title>AI Group Roleplays</title>" not in original:
            raise RuntimeError("image frontend did not load")
        if "no-store" not in headers.get("Cache-Control", ""):
            raise RuntimeError("index cache policy is missing")
        if "Content-Security-Policy" not in headers:
            raise RuntimeError("production CSP is missing")
        user = run("inspect", container, "--format", "{{.Config.User}}").stdout.strip()
        if user != "app":
            raise RuntimeError(f"container is not running as app: {user}")
        checks.append("production-startup")

        with tempfile.TemporaryDirectory(prefix="container-smoke-") as temp_dir:
            archive_path = Path(temp_dir) / "frontend.tar.gz"
            make_archive(archive_path)
            run("cp", str(archive_path), f"{container}:/tmp/frontend.tar.gz")
        deploy_code = (
            "from pathlib import Path; "
            "from app.services.frontend_deployer import deploy_archive_locked; "
            "print(deploy_archive_locked(Path('/tmp/frontend.tar.gz'), Path('/app/frontend/dist')))"
        )
        run("exec", container, "python", "-c", deploy_code)
        _, asset_headers, hot_asset = request(f"{base_url}/assets/smoke.js", 5.0)
        _, _, hot_root = request(f"{base_url}/", 5.0)
        if hot_root != b"<main>container-hot-release</main>" or hot_asset != b"container-hot":
            raise RuntimeError("hot deployment did not become active")
        if "immutable" not in asset_headers.get("Cache-Control", ""):
            raise RuntimeError("asset cache policy is missing")
        restart_count = run(
            "inspect", container, "--format", "{{.RestartCount}}"
        ).stdout.strip()
        if restart_count != "0":
            raise RuntimeError("hot deployment restarted the container")
        checks.append("hot-deploy-without-restart")

        rollback_code = (
            "from pathlib import Path; "
            "from app.services.frontend_deployer import rollback_frontend_locked; "
            "print(rollback_frontend_locked(Path('/app/frontend/dist')))"
        )
        run("exec", container, "python", "-c", rollback_code)
        _, _, rolled_back = request(f"{base_url}/", 5.0)
        if b"<title>AI Group Roleplays</title>" not in rolled_back:
            raise RuntimeError("rollback did not restore the image frontend")
        checks.append("rollback")

        run("stop", container)
        crash_script = (
            "rm -rf /app/frontend/dist.bak /app/frontend/.dist.staging-crash; "
            "mv /app/frontend/dist /app/frontend/dist.bak; "
            "mkdir -p /app/frontend/.dist.staging-crash; "
            "printf '<main>partial-release</main>' > "
            "/app/frontend/.dist.staging-crash/index.html"
        )
        run(
            "run",
            "--rm",
            "-v",
            f"{frontend_volume}:/app/frontend",
            "--entrypoint",
            "sh",
            args.image,
            "-lc",
            crash_script,
        )
        run("start", container)
        port = mapped_port(container)
        base_url = f"http://127.0.0.1:{port}"
        _, _, recovered = wait_for_root(base_url, args.timeout)
        if b"<title>AI Group Roleplays</title>" not in recovered:
            raise RuntimeError("startup recovery did not restore the complete frontend")
        orphan_check = run(
            "exec",
            container,
            "sh",
            "-lc",
            "test ! -e /app/frontend/.dist.staging-crash",
            check=False,
        )
        if orphan_check.returncode != 0:
            raise RuntimeError("startup recovery did not remove orphan staging")
        checks.append("startup-recovery")

        succeeded = True
        results["ok"] = True
        if args.json:
            print(json.dumps(results, ensure_ascii=False))
        else:
            print("Container smoke passed: " + ", ".join(checks))
        return 0
    except Exception as exc:
        results["ok"] = False
        results["error"] = str(exc)
        logs = run("logs", "--tail", "100", container, check=False).stdout
        if logs:
            results["logs"] = logs
        if args.json:
            print(json.dumps(results, ensure_ascii=False))
        else:
            print(f"Container smoke failed: {exc}")
            if logs:
                print(logs)
        return 1
    finally:
        if not args.keep or succeeded:
            run("rm", "-f", container, check=False)
            run("volume", "rm", data_volume, frontend_volume, check=False)


if __name__ == "__main__":
    raise SystemExit(main())
