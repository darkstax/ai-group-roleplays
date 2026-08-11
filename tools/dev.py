#!/usr/bin/env python3
import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def port_number(value: str) -> int:
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run FastAPI auto-reload and Vite HMR together."
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--backend-port", type=port_number, default=8000)
    parser.add_argument("--frontend-port", type=port_number, default=5173)
    parser.add_argument(
        "--api-target",
        help="Vite proxy target for frontend-only development (defaults to the backend port).",
    )
    parser.add_argument(
        "--install",
        action="store_true",
        help="Run npm ci before starting the frontend.",
    )
    parser.add_argument(
        "--no-backend-reload",
        action="store_true",
        help="Run the backend without uvicorn auto-reload.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--backend-only",
        action="store_true",
        help="Start only FastAPI (useful when Vite is already running).",
    )
    mode.add_argument(
        "--frontend-only",
        action="store_true",
        help="Start only Vite and proxy API requests to --api-target.",
    )
    args = parser.parse_args(argv)
    if args.backend_only and args.install:
        parser.error("--install cannot be used with --backend-only")
    if args.backend_only and args.api_target:
        parser.error("--api-target cannot be used with --backend-only")
    return args


def require_command(name: str) -> str:
    executable = shutil.which(name)
    if executable is None and os.name != "nt":
        user_executable = Path.home() / ".local" / "bin" / name
        if user_executable.is_file() and os.access(user_executable, os.X_OK):
            executable = str(user_executable)
    if executable is None:
        raise SystemExit(f"Required command not found: {name}")
    return executable


def port_is_available(host: str, port: int) -> bool:
    try:
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as error:
        raise SystemExit(f"Cannot resolve development host {host!r}: {error}") from error

    checked = False
    seen: set[tuple[int, tuple]] = set()
    for family, socktype, protocol, _, address in addresses:
        identity = (family, address)
        if identity in seen:
            continue
        seen.add(identity)
        checked = True
        with socket.socket(family, socktype, protocol) as probe:
            try:
                probe.bind(address)
            except OSError:
                return False
    return checked


def ensure_port_available(label: str, host: str, port: int, flag: str) -> None:
    if not port_is_available(host, port):
        raise SystemExit(
            f"[dev] {label} port {host}:{port} is already in use. "
            f"Stop the existing process or choose another port with {flag}."
        )


def build_backend_command(
    executable: str, args: argparse.Namespace
) -> list[str]:
    command = [
        executable,
        "run",
        "--with-requirements",
        "requirements.txt",
        "uvicorn",
        "app.main:app",
    ]
    if not args.no_backend_reload:
        command.append("--reload")
    command.extend([
        "--host",
        args.host,
        "--port",
        str(args.backend_port),
    ])
    return command


def build_frontend_command(
    executable: str, args: argparse.Namespace
) -> list[str]:
    return [
        executable,
        "run",
        "dev",
        "--",
        "--host",
        args.host,
        "--port",
        str(args.frontend_port),
        "--strictPort",
    ]


def frontend_environment(args: argparse.Namespace) -> dict[str, str]:
    api_target = args.api_target or f"http://127.0.0.1:{args.backend_port}"
    return {**os.environ, "VITE_API_PROXY_TARGET": api_target}


def stop_processes(processes: list[subprocess.Popen]) -> None:
    for process in processes:
        if process.poll() is None:
            process.terminate()
    deadline = time.monotonic() + 5
    for process in processes:
        if process.poll() is not None:
            continue
        try:
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            process.kill()


def main() -> int:
    args = parse_args()
    run_backend = not args.frontend_only
    run_frontend = not args.backend_only

    uv = require_command("uv") if run_backend else None
    npm = require_command("npm.cmd" if os.name == "nt" else "npm") if run_frontend else None

    if run_backend:
        ensure_port_available("Backend", args.host, args.backend_port, "--backend-port")
    if run_frontend:
        ensure_port_available("Frontend", args.host, args.frontend_port, "--frontend-port")

    if args.install:
        subprocess.run([npm, "ci"], cwd=ROOT / "frontend", check=True)

    processes: list[subprocess.Popen] = []
    process_names: list[str] = []
    try:
        if run_backend:
            print(f"[dev] API: http://{args.host}:{args.backend_port}", flush=True)
            processes.append(
                subprocess.Popen(build_backend_command(uv, args), cwd=ROOT / "backend")
            )
            process_names.append("Backend")

        if run_frontend:
            api_target = args.api_target or f"http://127.0.0.1:{args.backend_port}"
            print(f"[dev] App: http://{args.host}:{args.frontend_port}", flush=True)
            print(f"[dev] API proxy: {api_target}", flush=True)
            processes.append(
                subprocess.Popen(
                    build_frontend_command(npm, args),
                    cwd=ROOT / "frontend",
                    env=frontend_environment(args),
                )
            )
            process_names.append("Frontend")

        while True:
            for name, process in zip(process_names, processes, strict=True):
                return_code = process.poll()
                if return_code is not None:
                    print(
                        f"[dev] {name} exited with code {return_code}; stopping remaining processes.",
                        file=sys.stderr,
                        flush=True,
                    )
                    return return_code if return_code != 0 else 1
            time.sleep(0.25)
    except KeyboardInterrupt:
        print("\n[dev] Stopping development servers...", flush=True)
        return 0
    finally:
        stop_processes(processes)


if __name__ == "__main__":
    raise SystemExit(main())