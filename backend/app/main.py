import logging
import os
import secrets as _secrets
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.database import init_db, close_db
from app.services.ai_client import close_shared_client
from app.config import settings
from app.routers import auth, users, providers, rooms, relay, admin, setup, characters, worldbooks, passkey, ssh_auth, debug

# Configure security audit logger (outputs to same stream as uvicorn)
_audit_logger = logging.getLogger("security.audit")
_audit_logger.setLevel(logging.INFO)
if not _audit_logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(asctime)s %(message)s", datefmt="%Y-%m-%dT%H:%M:%S"))
    _audit_logger.addHandler(_h)

logger = logging.getLogger("uvicorn.error")

# Auto-generate first admin token if not set
if not settings.first_admin_token:
    settings.first_admin_token = _secrets.token_urlsafe(32)
    logger.info("=" * 60)
    logger.info("  First admin setup token: %s", settings.first_admin_token)
    logger.info("  Setup URL: http://<your-ip>:8000/setup?token=%s", settings.first_admin_token)
    logger.info("=" * 60)

# Warn about default JWT secret
if settings.secret_key == "change-me-in-production":
    logger.warning("=" * 60)
    logger.warning("  WARNING: JWT secret_key is the default value!")
    logger.warning("  Set SECRET_KEY env var before deploying to production.")
    logger.warning("=" * 60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await close_shared_client()
    await close_db()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.include_router(setup.router, prefix="/api/setup", tags=["setup"])
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(passkey.router, prefix="/api/auth", tags=["passkey"])
app.include_router(ssh_auth.router, prefix="/api/auth", tags=["ssh_auth"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(providers.router, prefix="/api/providers", tags=["providers"])
app.include_router(rooms.router, prefix="/api/rooms", tags=["rooms"])
app.include_router(relay.router, prefix="/api/rooms", tags=["relay"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])
app.include_router(characters.router, prefix="/api/characters", tags=["characters"])
app.include_router(worldbooks.router, prefix="/api/worldbooks", tags=["worldbooks"])
app.include_router(debug.router,     prefix="/api/debug",        tags=["debug"])

# Serve Vue SPA static files
_frontend_override = os.environ.get("FRONTEND_DIST")
frontend_dist = Path(_frontend_override) if _frontend_override else Path(__file__).parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        file_path = (frontend_dist / full_path).resolve()
        if not file_path.is_relative_to(frontend_dist.resolve()):
            return FileResponse(frontend_dist / "index.html")
        if file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(frontend_dist / "index.html")
