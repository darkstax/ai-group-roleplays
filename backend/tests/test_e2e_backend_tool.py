from pathlib import Path

import pytest

from tools import e2e_backend


def test_launcher_rejects_non_loopback_hosts():
    with pytest.raises(SystemExit):
        e2e_backend.parse_args(["--host", "0.0.0.0"])


def test_database_path_is_restricted_to_e2e_directory():
    resolved = e2e_backend.resolve_database_path(
        "frontend/.e2e-data/browser.db"
    )
    assert resolved == e2e_backend.E2E_DATA_ROOT / "browser.db"

    with pytest.raises(SystemExit, match="must stay under"):
        e2e_backend.resolve_database_path("data/chat.db")


def test_reset_database_removes_only_sqlite_companions(tmp_path, monkeypatch):
    data_root = tmp_path / ".e2e-data"
    monkeypatch.setattr(e2e_backend, "E2E_DATA_ROOT", data_root.resolve())
    database = e2e_backend.resolve_database_path(str(data_root / "browser.db"))
    database.parent.mkdir(parents=True)
    untouched = database.parent / "keep.txt"
    for path in (database, Path(f"{database}-wal"), Path(f"{database}-shm"), untouched):
        path.write_text("data", encoding="utf-8")

    e2e_backend.reset_database_files(database)

    assert not database.exists()
    assert not Path(f"{database}-wal").exists()
    assert not Path(f"{database}-shm").exists()
    assert untouched.read_text(encoding="utf-8") == "data"


def test_environment_overrides_use_isolated_nonproduction_values(tmp_path):
    database = tmp_path / "browser.db"
    environment = e2e_backend.environment_overrides(database)

    assert environment["APP_ENV"] == "test"
    assert environment["DATABASE_PATH"] == str(database)
    assert environment["FIRST_ADMIN_TOKEN"] == "e2e-setup-token"
    assert environment["ENABLE_DEBUG_API"] == "false"
    assert environment["ENABLE_FRONTEND_DEPLOY_API"] == "false"
