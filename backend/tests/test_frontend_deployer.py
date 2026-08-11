import io
import tarfile
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app import main as main_module
from app.config import Settings
from app.deps import require_admin_elevated
from app.main import create_app
from app.routers import frontend_deploy as frontend_deploy_router
from app.services.frontend_deployer import (
    FrontendDeployBusyError,
    FrontendDeployError,
    _extract_archive,
    _validate_archive_member,
    deploy_archive,
    deploy_archive_locked,
    frontend_release_id,
    frontend_operation_lock,
    recover_frontend_state_locked,
    frontend_status,
    frontend_status_locked,
    rollback_frontend,
    rollback_frontend_locked,
)


def _archive(tmp_path: Path, files: dict[str, bytes]) -> Path:
    archive_path = tmp_path / f"frontend-{len(list(tmp_path.glob('*.tar.gz')))}.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        for name, content in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
    return archive_path


def test_deploy_api_is_separate_from_debug_api(tmp_path):
    disabled_app = create_app(Settings(frontend_dist=str(tmp_path / "dist")))
    assert "/api/admin/frontend/status" not in {route.path for route in disabled_app.routes}

    enabled_app = create_app(
        Settings(
            enable_frontend_deploy_api=True,
            frontend_dist=str(tmp_path / "dist"),
        )
    )
    paths = {route.path for route in enabled_app.routes}
    assert "/api/admin/frontend/status" in paths
    assert "/api/admin/frontend/upload" in paths
    assert "/api/admin/frontend/rollback" in paths
    assert "/api/debug/data/state" not in paths


def test_valid_deploy_replaces_frontend_and_preserves_rollback(tmp_path):
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir()
    (dist_dir / "index.html").write_text("old", encoding="utf-8")

    result = deploy_archive(
        _archive(
            tmp_path,
            {
                "index.html": b"new",
                "assets/app.js": b"console.log('new')",
            },
        ),
        dist_dir,
    )

    assert result["ok"] is True
    assert result["file_count"] == 2
    assert result["total_size_mb"] == 0.0
    assert result["rollback_available"] is True
    assert result["release_id"].startswith("sha256:")
    assert (dist_dir / "index.html").read_text(encoding="utf-8") == "new"
    assert (tmp_path / "dist.bak" / "index.html").read_text(encoding="utf-8") == "old"
    assert frontend_status(dist_dir)["files"] == ["assets/app.js", "index.html"]


def test_release_id_matches_cross_language_vector_and_changes_with_content(tmp_path):
    dist_dir = tmp_path / "dist"
    (dist_dir / "dir").mkdir(parents=True)
    (dist_dir / "dir" / "b.bin").write_bytes(bytes([0, 255]))
    (dist_dir / "a.txt").write_bytes(b"A")

    release_id = frontend_release_id(dist_dir)

    assert release_id == "sha256:3c9e00eee57c43dbb603eed3a4a36f62f759db7f6e288fd24db05dd68333cb63"
    (dist_dir / "a.txt").write_bytes(b"B")
    assert frontend_release_id(dist_dir) != release_id


def test_invalid_deploy_does_not_touch_active_frontend(tmp_path):
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir()
    (dist_dir / "index.html").write_text("stable", encoding="utf-8")

    with pytest.raises(FrontendDeployError, match="index.html"):
        deploy_archive(_archive(tmp_path, {"assets/app.js": b"broken"}), dist_dir)

    assert (dist_dir / "index.html").read_text(encoding="utf-8") == "stable"
    assert not (tmp_path / "dist.bak").exists()


def test_rollback_swaps_current_and_previous_deployments(tmp_path):
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir()
    (dist_dir / "index.html").write_text("v1", encoding="utf-8")
    deploy_archive(_archive(tmp_path, {"index.html": b"v2"}), dist_dir)

    result = rollback_frontend(dist_dir)

    assert result["ok"] is True
    assert result["rollback_available"] is True
    assert (dist_dir / "index.html").read_text(encoding="utf-8") == "v1"
    assert (tmp_path / "dist.bak" / "index.html").read_text(encoding="utf-8") == "v2"


def test_cross_process_lock_rejects_overlapping_status_deploy_and_rollback(tmp_path):
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir()
    (dist_dir / "index.html").write_text("stable", encoding="utf-8")
    archive = _archive(tmp_path, {"index.html": b"next"})

    with frontend_operation_lock(dist_dir):
        with pytest.raises(FrontendDeployBusyError, match="operation is in progress"):
            frontend_status_locked(dist_dir)
        with pytest.raises(FrontendDeployBusyError, match="operation is in progress"):
            deploy_archive_locked(archive, dist_dir)
        with pytest.raises(FrontendDeployBusyError, match="operation is in progress"):
            rollback_frontend_locked(dist_dir)

    assert (dist_dir / "index.html").read_text(encoding="utf-8") == "stable"
    assert deploy_archive_locked(archive, dist_dir)["ok"] is True
    assert (dist_dir / "index.html").read_text(encoding="utf-8") == "next"


def test_recovery_restores_backup_after_interrupted_deploy(tmp_path):
    dist_dir = tmp_path / "dist"
    backup_dir = tmp_path / "dist.bak"
    staging_dir = tmp_path / ".dist.staging-interrupted"
    backup_dir.mkdir()
    staging_dir.mkdir()
    (backup_dir / "index.html").write_text("stable", encoding="utf-8")
    (staging_dir / "index.html").write_text("uncommitted", encoding="utf-8")

    result = recover_frontend_state_locked(dist_dir)

    assert result == {
        "active_available": True,
        "rollback_available": False,
        "actions": ["restored_backup_to_active", "removed_orphan_staging"],
    }
    assert (dist_dir / "index.html").read_text(encoding="utf-8") == "stable"
    assert not backup_dir.exists()
    assert not staging_dir.exists()


def test_recovery_completes_interrupted_rollback_and_preserves_reverse_swap(tmp_path):
    dist_dir = tmp_path / "dist"
    backup_dir = tmp_path / "dist.bak"
    rollback_dir = tmp_path / ".dist.rollback-interrupted"
    backup_dir.mkdir()
    rollback_dir.mkdir()
    (backup_dir / "index.html").write_text("previous", encoding="utf-8")
    (rollback_dir / "index.html").write_text("current", encoding="utf-8")

    result = recover_frontend_state_locked(dist_dir)

    assert result["active_available"] is True
    assert result["rollback_available"] is True
    assert result["actions"] == [
        "restored_backup_to_active",
        "preserved_interrupted_rollback_as_backup",
    ]
    assert (dist_dir / "index.html").read_text(encoding="utf-8") == "previous"
    assert (backup_dir / "index.html").read_text(encoding="utf-8") == "current"

    rollback_frontend_locked(dist_dir)
    assert (dist_dir / "index.html").read_text(encoding="utf-8") == "current"


def test_recovery_removes_invalid_backup_and_orphan_work_dirs(tmp_path):
    dist_dir = tmp_path / "dist"
    backup_dir = tmp_path / "dist.bak"
    staging_dir = tmp_path / ".dist.staging-orphan"
    rollback_dir = tmp_path / ".dist.rollback-orphan"
    dist_dir.mkdir()
    backup_dir.mkdir()
    staging_dir.mkdir()
    rollback_dir.mkdir()
    (dist_dir / "index.html").write_text("active", encoding="utf-8")
    (backup_dir / "partial.js").write_text("broken", encoding="utf-8")
    (staging_dir / "partial.js").write_text("broken", encoding="utf-8")
    (rollback_dir / "partial.js").write_text("broken", encoding="utf-8")

    result = recover_frontend_state_locked(dist_dir)

    assert result["active_available"] is True
    assert result["rollback_available"] is False
    assert set(result["actions"]) == {
        "removed_invalid_backup",
        "removed_orphan_staging",
        "removed_orphan_rollback",
    }
    assert not backup_dir.exists()
    assert not staging_dir.exists()
    assert not rollback_dir.exists()
    assert frontend_status_locked(dist_dir)["rollback_available"] is False


@pytest.mark.asyncio
async def test_busy_deploy_operations_return_retryable_conflicts(tmp_path, monkeypatch):
    app = create_app(
        Settings(
            enable_frontend_deploy_api=True,
            frontend_dist=str(tmp_path / "dist"),
        )
    )

    async def elevated_admin():
        return {"id": 1, "role": "admin", "auth_level": "elevated"}

    app.dependency_overrides[require_admin_elevated] = elevated_admin

    def busy(*_args):
        raise FrontendDeployBusyError("Another frontend deployment operation is in progress")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        monkeypatch.setattr(frontend_deploy_router, "frontend_status_locked", busy)
        status_response = await client.get("/api/admin/frontend/status")

        monkeypatch.setattr(frontend_deploy_router, "deploy_archive_locked", busy)
        upload_response = await client.put(
            "/api/admin/frontend/upload",
            files={"file": ("frontend.tar.gz", b"archive", "application/gzip")},
        )

        monkeypatch.setattr(frontend_deploy_router, "rollback_frontend_locked", busy)
        rollback_response = await client.post("/api/admin/frontend/rollback")

    for response in (status_response, upload_response, rollback_response):
        assert response.status_code == 409
        assert response.headers["retry-after"] == "1"
        assert response.json()["detail"] == (
            "Another frontend deployment operation is in progress"
        )


@pytest.mark.asyncio
async def test_first_frontend_deploy_becomes_live_without_app_restart(tmp_path):
    dist_dir = tmp_path / "frontend" / "dist"
    app = create_app(Settings(frontend_dist=str(dist_dir)))
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        before = await client.get("/")
        assert before.status_code == 503
        assert before.json()["detail"] == "Frontend is not deployed"
        assert before.headers["cache-control"] == "no-cache, no-store, must-revalidate"

        deploy_archive_locked(
            _archive(
                tmp_path,
                {
                    "index.html": b"<main>first release</main>",
                    "assets/app.js": b"console.log('ready')",
                },
            ),
            dist_dir,
        )

        after = await client.get("/")
        direct_index = await client.get("/index.html")
        spa_fallback = await client.get("/rooms/123")
        asset = await client.get("/assets/app.js")
        cached_asset = await client.get(
            "/assets/app.js",
            headers={"If-None-Match": asset.headers["etag"]},
        )

    assert after.status_code == 200
    assert after.text == "<main>first release</main>"
    for response in (after, direct_index, spa_fallback):
        assert response.headers["cache-control"] == "no-cache, no-store, must-revalidate"
        assert response.headers["pragma"] == "no-cache"
    assert asset.status_code == 200
    assert asset.text == "console.log('ready')"
    assert asset.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert cached_asset.status_code == 304
    assert cached_asset.headers["cache-control"] == "public, max-age=31536000, immutable"


def test_compose_mounts_frontend_parent_for_atomic_directory_switches():
    compose = (Path(__file__).parents[2] / "docker-compose.yml").read_text(
        encoding="utf-8"
    )

    assert "frontend-data:/app/frontend" in compose
    assert "FRONTEND_DIST=/app/frontend/dist" in compose
    assert "frontend-dist:/app/frontend/dist" not in compose


@pytest.mark.asyncio
async def test_app_lifespan_runs_frontend_recovery_before_serving(tmp_path, monkeypatch):
    dist_dir = tmp_path / "frontend" / "dist"
    calls: list[tuple[str, Path | None]] = []

    def recover(path: Path):
        calls.append(("recover", path))
        return {"active_available": False, "rollback_available": False, "actions": []}

    async def init_db():
        calls.append(("init_db", None))

    async def close_shared_client():
        calls.append(("close_shared_client", None))

    async def close_db():
        calls.append(("close_db", None))

    monkeypatch.setattr(main_module, "recover_frontend_state_locked", recover)
    monkeypatch.setattr(main_module, "init_db", init_db)
    monkeypatch.setattr(main_module, "close_shared_client", close_shared_client)
    monkeypatch.setattr(main_module, "close_db", close_db)

    app = create_app(Settings(frontend_dist=str(dist_dir)))
    async with app.router.lifespan_context(app):
        assert calls == [("recover", dist_dir), ("init_db", None)]

    assert calls[-2:] == [("close_shared_client", None), ("close_db", None)]


@pytest.mark.asyncio
async def test_production_responses_include_security_and_api_cache_headers(tmp_path):
    dist_dir = tmp_path / "frontend" / "dist"
    dist_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<main>secure</main>", encoding="utf-8")
    app = create_app(
        Settings(
            environment="production",
            secret_key="s" * 48,
            admin_master_key="admin-master-key",
            first_admin_token="first-admin-token",
            public_origin="https://chat.example.com",
            webauthn_rp_id="chat.example.com",
            frontend_dist=str(dist_dir),
        )
    )
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="https://chat.example.com") as client:
        frontend = await client.get("/")
        missing_api = await client.get("/api/not-registered")

    for response in (frontend, missing_api):
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["strict-transport-security"] == (
            "max-age=31536000; includeSubDomains"
        )
        assert "default-src 'self'" in response.headers["content-security-policy"]
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert frontend.headers["cache-control"] == "no-cache, no-store, must-revalidate"
    assert missing_api.status_code == 404
    assert missing_api.headers["cache-control"] == "no-store"


def test_deploy_rejects_symlink_entries_before_switching(tmp_path):
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir()
    (dist_dir / "index.html").write_text("stable", encoding="utf-8")
    archive_path = tmp_path / "symlink.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        index = tarfile.TarInfo("index.html")
        index.size = 3
        archive.addfile(index, io.BytesIO(b"new"))
        link = tarfile.TarInfo("assets/link")
        link.type = tarfile.SYMTYPE
        link.linkname = "../../outside"
        archive.addfile(link)

    with pytest.raises(FrontendDeployError, match="Unsupported archive entry type"):
        deploy_archive(archive_path, dist_dir)

    assert (dist_dir / "index.html").read_text(encoding="utf-8") == "stable"


@pytest.mark.parametrize(
    ("member_name", "member_type"),
    [
        ("link", tarfile.SYMTYPE),
        ("hardlink", tarfile.LNKTYPE),
        ("device", tarfile.CHRTYPE),
        ("fifo", tarfile.FIFOTYPE),
    ],
)
def test_validate_archive_member_rejects_special_members(tmp_path, member_name, member_type):
    root = tmp_path / "dist"
    root.mkdir()

    member = tarfile.TarInfo(member_name)
    member.type = member_type
    if member_type in {tarfile.SYMTYPE, tarfile.LNKTYPE}:
        member.linkname = "../escape"

    with pytest.raises(FrontendDeployError, match="Unsupported archive entry type"):
        _validate_archive_member(root, member)


def test_extract_archive_rejects_member_resolving_outside_dist(tmp_path):
    staging = tmp_path / "staging"
    staging.mkdir()
    (staging / "escape").symlink_to(tmp_path / "outside")

    archive_path = tmp_path / "escape.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        index = tarfile.TarInfo("index.html")
        index.size = 2
        archive.addfile(index, io.BytesIO(b"ok"))
        escaped = tarfile.TarInfo("escape/pwned.txt")
        escaped.size = 1
        archive.addfile(escaped, io.BytesIO(b"x"))

    with pytest.raises(FrontendDeployError, match="Unsafe path in archive"):
        _extract_archive(archive_path, staging)

    assert not (staging / "escape" / "pwned.txt").exists()


def test_extract_archive_writes_regular_files(tmp_path):
    staging = tmp_path / "staging"
    staging.mkdir()

    archive_path = tmp_path / "regular.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        directory = tarfile.TarInfo("assets")
        directory.type = tarfile.DIRTYPE
        archive.addfile(directory)
        script = tarfile.TarInfo("assets/app.js")
        payload = b"console.log('ok')"
        script.size = len(payload)
        archive.addfile(script, io.BytesIO(payload))

    count = _extract_archive(archive_path, staging)

    assert count == 1
    assert (staging / "assets" / "app.js").read_bytes() == b"console.log('ok')"
