import asyncio
import logging
import os
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile

from app.deps import require_admin_elevated
from app.models import FrontendDeployResponse, FrontendStatusResponse
from app.services.frontend_deployer import (
    FrontendDeployBusyError,
    FrontendDeployError,
    deploy_archive_locked,
    frontend_status_locked,
    rollback_frontend_locked,
)


router = APIRouter()
logger = logging.getLogger("security.audit")
_MAX_ARCHIVE_BYTES = 50 * 1024 * 1024
_UPLOAD_CHUNK_BYTES = 1024 * 1024


def _dist_dir(request: Request) -> Path:
    return Path(request.app.state.frontend_dist)


@router.get("/status", response_model=FrontendStatusResponse)
async def get_status(
    request: Request,
    admin: dict = Depends(require_admin_elevated),
):
    try:
        status = await asyncio.to_thread(frontend_status_locked, _dist_dir(request))
    except FrontendDeployBusyError as exc:
        raise _busy_response(exc) from exc
    logger.info(
        "frontend_deploy_status admin_id=%s files=%s",
        admin.get("id"),
        status["file_count"],
    )
    return status


@router.put("/upload", response_model=FrontendDeployResponse)
async def upload_frontend(
    request: Request,
    file: UploadFile = File(...),
    admin: dict = Depends(require_admin_elevated),
):
    if not file.filename or not file.filename.lower().endswith((".tar.gz", ".tgz")):
        raise HTTPException(400, "Expected a .tar.gz or .tgz archive")

    temp_path: Path | None = None
    try:
        temp_path = await _store_upload(file)
        result = await asyncio.to_thread(
            deploy_archive_locked,
            temp_path,
            _dist_dir(request),
        )
        logger.info(
            "frontend_deploy_upload admin_id=%s files=%s size_mb=%s release_id=%s",
            admin.get("id"),
            result["file_count"],
            result["total_size_mb"],
            result["release_id"],
        )
        return result
    except FrontendDeployBusyError as exc:
        raise _busy_response(exc) from exc
    except FrontendDeployError as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        if temp_path is not None:
            await asyncio.to_thread(_unlink_if_exists, temp_path)


@router.post("/rollback", response_model=FrontendStatusResponse)
async def rollback(
    request: Request,
    admin: dict = Depends(require_admin_elevated),
):
    try:
        result = await asyncio.to_thread(rollback_frontend_locked, _dist_dir(request))
    except FrontendDeployBusyError as exc:
        raise _busy_response(exc) from exc
    except FrontendDeployError as exc:
        raise HTTPException(409, str(exc)) from exc
    logger.info(
        "frontend_deploy_rollback admin_id=%s files=%s",
        admin.get("id"),
        result["file_count"],
    )
    return result


async def _store_upload(file: UploadFile) -> Path:
    path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as output:
            path = Path(output.name)
            total = 0
            while chunk := await file.read(_UPLOAD_CHUNK_BYTES):
                total += len(chunk)
                if total > _MAX_ARCHIVE_BYTES:
                    raise HTTPException(413, "Archive too large (max 50 MB)")
                await asyncio.to_thread(output.write, chunk)
        return path
    except Exception:
        if path is not None:
            await asyncio.to_thread(_unlink_if_exists, path)
        raise


def _unlink_if_exists(path: Path) -> None:
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


def _busy_response(exc: FrontendDeployBusyError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=str(exc),
        headers={"Retry-After": "1"},
    )
