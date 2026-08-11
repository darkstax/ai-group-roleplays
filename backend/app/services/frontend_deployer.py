import hashlib
import errno
import os
import shutil
import struct
import tarfile
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


MAX_ARCHIVE_FILES = 500
MAX_UNPACKED_BYTES = 100 * 1024 * 1024


class FrontendDeployError(ValueError):
    pass


class FrontendDeployBusyError(FrontendDeployError):
    pass


@contextmanager
def frontend_operation_lock(
    dist_dir: Path,
    *,
    blocking: bool = False,
) -> Iterator[None]:
    """Hold a cross-process lock for one frontend operation."""
    dist_dir = dist_dir.resolve()
    dist_dir.parent.mkdir(parents=True, exist_ok=True)
    lock_path = dist_dir.parent / f".{dist_dir.name}.deploy.lock"
    lock_file = lock_path.open("a+b")
    acquired = False
    try:
        _try_lock_file(lock_file, blocking=blocking)
        acquired = True
        yield
    except FrontendDeployBusyError:
        raise
    finally:
        if acquired:
            _unlock_file(lock_file)
        lock_file.close()


def frontend_status_locked(dist_dir: Path) -> dict:
    with frontend_operation_lock(dist_dir):
        return frontend_status(dist_dir)


def deploy_archive_locked(archive_path: Path, dist_dir: Path) -> dict:
    with frontend_operation_lock(dist_dir):
        return deploy_archive(archive_path, dist_dir)


def rollback_frontend_locked(dist_dir: Path) -> dict:
    with frontend_operation_lock(dist_dir):
        return rollback_frontend(dist_dir)


def recover_frontend_state_locked(dist_dir: Path) -> dict:
    dist_dir = dist_dir.resolve()
    if not dist_dir.parent.exists():
        return {
            "active_available": False,
            "rollback_available": False,
            "actions": [],
        }
    with frontend_operation_lock(dist_dir, blocking=True):
        return recover_frontend_state(dist_dir)


def frontend_status(dist_dir: Path) -> dict:
    if not dist_dir.exists():
        return {
            "file_count": 0,
            "total_size_mb": 0,
            "last_modified": None,
            "files": [],
            "release_id": None,
            "rollback_available": _is_valid_frontend_dir(_backup_dir(dist_dir)),
        }

    files: list[str] = []
    total_size = 0
    newest_mtime = 0.0
    for file_path in sorted(dist_dir.rglob("*")):
        if not file_path.is_file():
            continue
        files.append(file_path.relative_to(dist_dir).as_posix())
        stat = file_path.stat()
        total_size += stat.st_size
        newest_mtime = max(newest_mtime, stat.st_mtime)

    return {
        "file_count": len(files),
        "total_size_mb": round(total_size / 1_000_000, 2),
        "last_modified": (
            datetime.fromtimestamp(newest_mtime, tz=timezone.utc).isoformat()
            if files
            else None
        ),
        "files": files,
        "release_id": frontend_release_id(dist_dir),
        "rollback_available": _is_valid_frontend_dir(_backup_dir(dist_dir)),
    }


def recover_frontend_state(dist_dir: Path) -> dict:
    """Repair directory states left by a process exit between atomic renames."""
    dist_dir = dist_dir.resolve()
    parent = dist_dir.parent
    backup_dir = _backup_dir(dist_dir)
    staging_dirs = list(parent.glob(f".{dist_dir.name}.staging-*"))
    rollback_dirs = list(parent.glob(f".{dist_dir.name}.rollback-*"))
    actions: list[str] = []

    if not _is_valid_frontend_dir(dist_dir):
        if _is_valid_frontend_dir(backup_dir):
            _remove_path(dist_dir)
            os.replace(backup_dir, dist_dir)
            actions.append("restored_backup_to_active")
        else:
            candidate = _newest_valid_dir(rollback_dirs)
            if candidate is not None:
                _remove_path(dist_dir)
                os.replace(candidate, dist_dir)
                rollback_dirs.remove(candidate)
                actions.append("restored_interrupted_rollback_to_active")

    if _is_valid_frontend_dir(dist_dir) and not _is_valid_frontend_dir(backup_dir):
        candidate = _newest_valid_dir(rollback_dirs)
        if candidate is not None:
            _remove_path(backup_dir)
            os.replace(candidate, backup_dir)
            rollback_dirs.remove(candidate)
            actions.append("preserved_interrupted_rollback_as_backup")
        elif backup_dir.exists():
            _remove_path(backup_dir)
            actions.append("removed_invalid_backup")

    for staging_dir in staging_dirs:
        _remove_path(staging_dir)
        actions.append("removed_orphan_staging")
    for rollback_dir in rollback_dirs:
        _remove_path(rollback_dir)
        actions.append("removed_orphan_rollback")

    return {
        "active_available": _is_valid_frontend_dir(dist_dir),
        "rollback_available": _is_valid_frontend_dir(backup_dir),
        "actions": actions,
    }


def frontend_release_id(dist_dir: Path) -> str | None:
    entries: list[tuple[bytes, Path]] = []
    for file_path in dist_dir.rglob("*"):
        if file_path.is_file():
            relative = file_path.relative_to(dist_dir).as_posix().encode("utf-8")
            entries.append((relative, file_path))
    if not entries:
        return None

    digest = hashlib.sha256()
    for relative, file_path in sorted(entries, key=lambda entry: entry[0]):
        size = file_path.stat().st_size
        digest.update(struct.pack(">I", len(relative)))
        digest.update(relative)
        digest.update(struct.pack(">Q", size))
        with file_path.open("rb") as source:
            while chunk := source.read(1024 * 1024):
                digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


def deploy_archive(archive_path: Path, dist_dir: Path) -> dict:
    dist_dir = dist_dir.resolve()
    dist_dir.parent.mkdir(parents=True, exist_ok=True)
    staging_dir = Path(
        tempfile.mkdtemp(prefix=f".{dist_dir.name}.staging-", dir=dist_dir.parent)
    )
    backup_dir = _backup_dir(dist_dir)
    previous_moved = False

    try:
        file_count = _extract_archive(archive_path, staging_dir)
        if not (staging_dir / "index.html").is_file():
            raise FrontendDeployError("Archive must contain index.html at root")

        if backup_dir.exists():
            shutil.rmtree(backup_dir)
        if dist_dir.exists():
            os.replace(dist_dir, backup_dir)
            previous_moved = True

        try:
            os.replace(staging_dir, dist_dir)
        except Exception:
            if previous_moved and backup_dir.exists() and not dist_dir.exists():
                os.replace(backup_dir, dist_dir)
            raise

        status = frontend_status(dist_dir)
        return {
            "ok": True,
            "file_count": file_count,
            "total_size_mb": status["total_size_mb"],
            "release_id": status["release_id"],
            "rollback_available": status["rollback_available"],
        }
    except (tarfile.TarError, OSError) as exc:
        raise FrontendDeployError(f"Invalid or unreadable frontend archive: {exc}") from exc
    finally:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)


def rollback_frontend(dist_dir: Path) -> dict:
    dist_dir = dist_dir.resolve()
    backup_dir = _backup_dir(dist_dir)
    if not backup_dir.is_dir() or not (backup_dir / "index.html").is_file():
        raise FrontendDeployError("No valid frontend rollback is available")

    current_dir = Path(
        tempfile.mkdtemp(prefix=f".{dist_dir.name}.rollback-", dir=dist_dir.parent)
    )
    current_dir.rmdir()
    current_moved = False
    try:
        if dist_dir.exists():
            os.replace(dist_dir, current_dir)
            current_moved = True
        os.replace(backup_dir, dist_dir)
        if current_moved:
            os.replace(current_dir, backup_dir)
    except OSError as exc:
        if current_moved and current_dir.exists() and not dist_dir.exists():
            os.replace(current_dir, dist_dir)
        raise FrontendDeployError(f"Frontend rollback failed: {exc}") from exc
    finally:
        if current_dir.exists():
            shutil.rmtree(current_dir, ignore_errors=True)

    status = frontend_status(dist_dir)
    return {"ok": True, **status}


def _backup_dir(dist_dir: Path) -> Path:
    return dist_dir.parent / f"{dist_dir.name}.bak"


def _try_lock_file(lock_file, *, blocking: bool) -> None:
    if os.name == "nt":
        import msvcrt

        lock_file.seek(0, os.SEEK_END)
        if lock_file.tell() == 0:
            lock_file.write(b"\0")
            lock_file.flush()
        lock_file.seek(0)
        try:
            mode = msvcrt.LK_LOCK if blocking else msvcrt.LK_NBLCK
            msvcrt.locking(lock_file.fileno(), mode, 1)
        except OSError as exc:
            raise FrontendDeployBusyError(
                "Another frontend deployment operation is in progress"
            ) from exc
        return

    import fcntl

    try:
        mode = fcntl.LOCK_EX if blocking else fcntl.LOCK_EX | fcntl.LOCK_NB
        fcntl.flock(lock_file.fileno(), mode)
    except OSError as exc:
        if exc.errno not in {errno.EACCES, errno.EAGAIN}:
            raise
        raise FrontendDeployBusyError(
            "Another frontend deployment operation is in progress"
        ) from exc


def _unlock_file(lock_file) -> None:
    if os.name == "nt":
        import msvcrt

        lock_file.seek(0)
        msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
        return

    import fcntl

    fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _is_valid_frontend_dir(path: Path) -> bool:
    return path.is_dir() and (path / "index.html").is_file()


def _newest_valid_dir(paths: list[Path]) -> Path | None:
    valid = [path for path in paths if _is_valid_frontend_dir(path)]
    return max(valid, key=lambda path: path.stat().st_mtime, default=None)


def _remove_path(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path, ignore_errors=True)
        return
    try:
        path.unlink()
    except FileNotFoundError:
        pass


def _extract_archive(archive_path: Path, staging_dir: Path) -> int:
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()
        if len(members) > MAX_ARCHIVE_FILES:
            raise FrontendDeployError(
                f"Too many archive entries (max {MAX_ARCHIVE_FILES})"
            )

        total_size = 0
        targets: list[tuple[tarfile.TarInfo, Path]] = []
        for member in members:
            target = _validate_archive_member(staging_dir, member)
            total_size += member.size
            if total_size > MAX_UNPACKED_BYTES:
                raise FrontendDeployError(
                    f"Unpacked archive is too large (max {MAX_UNPACKED_BYTES // 1024 // 1024} MB)"
                )
            targets.append((member, target))

        file_count = 0
        for member, target in targets:
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue

            target.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member)
            if source is None:
                raise FrontendDeployError(f"Cannot read archive entry: {member.name}")
            with source, target.open("wb") as output:
                shutil.copyfileobj(source, output)
            file_count += 1
        return file_count


def _validate_archive_member(root: Path, member: tarfile.TarInfo) -> Path:
    name = member.name.replace("\\", "/")
    parts = [part for part in name.split("/") if part not in {"", "."}]
    if name.startswith("/") or ".." in parts:
        raise FrontendDeployError(f"Unsafe path in archive: {member.name}")
    if (
        member.issym()
        or member.islnk()
        or member.isdev()
        or member.isfifo()
        or member.issparse()
    ):
        raise FrontendDeployError(f"Unsupported archive entry type: {member.name}")
    if not member.isfile() and not member.isdir():
        raise FrontendDeployError(f"Unsupported archive entry type: {member.name}")
    if member.size < 0:
        raise FrontendDeployError(f"Invalid archive entry size: {member.name}")

    target = (root / "/".join(parts)).resolve()
    if not target.is_relative_to(root.resolve()):
        raise FrontendDeployError(f"Unsafe path in archive: {member.name}")
    return target
