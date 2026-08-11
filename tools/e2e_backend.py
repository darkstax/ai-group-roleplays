#!/usr/bin/env python3
import argparse
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
E2E_DATA_ROOT = (ROOT / "frontend" / ".e2e-data").resolve()


def port_number(value: str) -> int:
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def loopback_host(value: str) -> str:
    if value not in {"127.0.0.1", "localhost", "::1"}:
        raise argparse.ArgumentTypeError("host must be a loopback address")
    return value


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run an isolated FastAPI instance for browser integration tests."
    )
    parser.add_argument("--host", type=loopback_host, default="127.0.0.1")
    parser.add_argument("--port", type=port_number, default=4191)
    parser.add_argument(
        "--database",
        default="frontend/.e2e-data/integration.db",
        help="SQLite path under frontend/.e2e-data/.",
    )
    parser.add_argument(
        "--keep-database",
        action="store_true",
        help="Do not reset the database before startup (for failure investigation).",
    )
    return parser.parse_args(argv)


def resolve_database_path(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if not path.is_relative_to(E2E_DATA_ROOT):
        raise SystemExit(
            f"E2E database must stay under {E2E_DATA_ROOT}: {path}"
        )
    return path


def reset_database_files(database: Path) -> None:
    database.parent.mkdir(parents=True, exist_ok=True)
    for candidate in (
        database,
        Path(f"{database}-wal"),
        Path(f"{database}-shm"),
    ):
        candidate.unlink(missing_ok=True)


def environment_overrides(database: Path) -> dict[str, str]:
    return {
        "ENVIRONMENT": "test",
        "APP_ENV": "test",
        "DATABASE_PATH": str(database),
        "SECRET_KEY": "e2e-only-secret-key-not-for-production",
        "ADMIN_MASTER_KEY": "e2e-only-admin-master-key",
        "FIRST_ADMIN_TOKEN": "e2e-setup-token",
        "PUBLIC_ORIGIN": "http://127.0.0.1:4190",
        "WEBAUTHN_RP_ID": "127.0.0.1",
        "ENABLE_DEBUG_API": "false",
        "ENABLE_FRONTEND_DEPLOY_API": "false",
    }


def main() -> None:
    args = parse_args()
    database = resolve_database_path(args.database)
    if not args.keep_database:
        reset_database_files(database)
    os.environ.update(environment_overrides(database))

    backend_dir = ROOT / "backend"
    os.chdir(backend_dir)
    sys.path.insert(0, str(backend_dir))

    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        log_level="warning",
        access_log=False,
    )


if __name__ == "__main__":
    main()
