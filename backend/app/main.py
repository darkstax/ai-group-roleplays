import secrets as _secrets
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.database import init_db, close_db
from app.config import settings
from app.routers import auth, users, providers, rooms, relay, admin, setup

# Auto-generate first admin token if not set
if not settings.first_admin_token:
    settings.first_admin_token = _secrets.token_urlsafe(32)
    print(f"\n{'='*60}")
    print(f"  First admin setup token: {settings.first_admin_token}")
    print(f"  Setup URL: http://<your-ip>:8000/setup?token={settings.first_admin_token}")
    print(f"{'='*60}\n")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await close_db()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.include_router(setup.router, prefix="/api/setup", tags=["setup"])
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(providers.router, prefix="/api/providers", tags=["providers"])
app.include_router(rooms.router, prefix="/api/rooms", tags=["rooms"])
app.include_router(relay.router, prefix="/api/rooms", tags=["relay"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])

# Serve Vue SPA static files
frontend_dist = Path(__file__).parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        file_path = frontend_dist / full_path
        if file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(frontend_dist / "index.html")
