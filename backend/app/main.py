import asyncio
import logging
import os
import secrets as _secrets
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.database import init_db, close_db
from app.services.ai_client import close_shared_client
from app.services.frontend_deployer import recover_frontend_state_locked
from app.config import settings
from app.routers import auth, users, providers, rooms, relay, admin, setup, characters, worldbooks, passkey, ssh_auth

# Configure security audit logger (outputs to same stream as uvicorn)
_audit_logger = logging.getLogger("security.audit")
_audit_logger.setLevel(logging.INFO)
if not _audit_logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(asctime)s %(message)s", datefmt="%Y-%m-%dT%H:%M:%S"))
    _audit_logger.addHandler(_h)

logger = logging.getLogger("uvicorn.error")

_INDEX_CACHE_HEADERS = {
    "Cache-Control": "no-cache, no-store, must-revalidate",
    "Pragma": "no-cache",
    "Expires": "0",
}
_FILE_CACHE_HEADERS = {"Cache-Control": "public, max-age=3600"}
_CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src 'self' data: https://fonts.gstatic.com",
        "img-src 'self' data: https:",
        "connect-src 'self' wss:",
        "worker-src 'self' blob:",
        "manifest-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)


class ImmutableStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        if response.status_code in {200, 304}:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response

# Auto-generate first admin token if not set
if not settings.first_admin_token:
    if settings.is_production:
        raise RuntimeError("FIRST_ADMIN_TOKEN must be configured explicitly in production")
    settings.first_admin_token = _secrets.token_urlsafe(32)
    logger.info("First admin setup token generated for development startup")
elif settings.is_production:
    logger.info("First admin setup token configured")
else:
    logger.info("First admin setup token configured: %s", settings.first_admin_token)

# Warn about default JWT secret
if settings.secret_key == "change-me-in-production":
    logger.warning("=" * 60)
    logger.warning("  WARNING: JWT secret_key is the default value!")
    logger.warning("  Set SECRET_KEY env var before deploying to production.")
    logger.warning("=" * 60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    recovery = await asyncio.to_thread(
        recover_frontend_state_locked,
        Path(app.state.frontend_dist),
    )
    if recovery["actions"]:
        logger.warning(
            "Frontend deployment state recovered: %s",
            ", ".join(recovery["actions"]),
        )
    await init_db()
    yield
    await close_shared_client()
    await close_db()


def create_app(app_settings: object = settings) -> FastAPI:
    app = FastAPI(title=app_settings.app_name, lifespan=lifespan)

    @app.middleware("http")
    async def apply_response_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.url.path == "/api" or request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        if app_settings.is_production:
            response.headers.setdefault("Content-Security-Policy", _CSP)
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
            response.headers.setdefault(
                "Permissions-Policy",
                "camera=(), microphone=(), geolocation=()",
            )
            if app_settings.public_origin.lower().startswith("https://"):
                response.headers.setdefault(
                    "Strict-Transport-Security",
                    "max-age=31536000; includeSubDomains",
                )
        return response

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

    if app_settings.enable_debug_api:
        from app.routers import debug

        app.include_router(debug.router, prefix="/api/debug", tags=["debug"])
        logger.warning("Debug API enabled")

    if app_settings.enable_frontend_deploy_api:
        from app.routers import frontend_deploy

        app.include_router(
            frontend_deploy.router,
            prefix="/api/admin/frontend",
            tags=["frontend-deploy"],
        )
        logger.warning("Frontend deploy API enabled")

    # Serve Vue SPA static files
    _frontend_override = app_settings.frontend_dist or os.environ.get("FRONTEND_DIST")
    frontend_dist = Path(_frontend_override) if _frontend_override else Path(__file__).parent.parent / "frontend" / "dist"
    app.state.frontend_dist = frontend_dist
    app.mount(
        "/assets",
        ImmutableStaticFiles(directory=frontend_dist / "assets", check_dir=False),
        name="assets",
    )

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(404, "Not Found")
        index_path = frontend_dist / "index.html"
        file_path = (frontend_dist / full_path).resolve()
        if file_path.is_relative_to(frontend_dist.resolve()) and file_path.is_file():
            headers = (
                _INDEX_CACHE_HEADERS
                if file_path == index_path.resolve()
                else _FILE_CACHE_HEADERS
            )
            return FileResponse(file_path, headers=headers)
        if not index_path.is_file():
            raise HTTPException(
                503,
                "Frontend is not deployed",
                headers=_INDEX_CACHE_HEADERS,
            )
        return FileResponse(index_path, headers=_INDEX_CACHE_HEADERS)

    return app


app = create_app()
