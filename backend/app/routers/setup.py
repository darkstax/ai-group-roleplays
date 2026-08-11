from fastapi import APIRouter, Depends, HTTPException
from app.database import get_db
from app.crypto import hash_password
from app.models import SetupInitRequest
from app.config import settings
from app.services.auth_sessions import issue_session_tokens
import aiosqlite

router = APIRouter()


@router.get("/status")
async def setup_status(db: aiosqlite.Connection = Depends(get_db)):
    admins = await db.execute_fetchall("SELECT id FROM users WHERE role = 'admin'")
    return {"setup_complete": len(admins) > 0}


@router.post("/init")
async def init_admin(req: SetupInitRequest, db: aiosqlite.Connection = Depends(get_db)):
    if not settings.first_admin_token:
        raise HTTPException(400, "Setup token is not configured or has already been used")
    if req.token != settings.first_admin_token:
        raise HTTPException(403, "Invalid setup token")

    existing = await db.execute_fetchall("SELECT id FROM users WHERE role = 'admin'")
    if existing:
        raise HTTPException(400, "Admin already exists")

    pw_hash = hash_password(req.password)
    cursor = await db.execute(
        """INSERT INTO users (username, password_hash, role, encrypted_blob, salt, iv)
           VALUES (?, ?, 'admin', ?, ?, ?)""",
        (req.username, pw_hash, req.encrypted_blob, req.salt, req.iv),
    )
    user_id = cursor.lastrowid
    token, refresh = await issue_session_tokens(
        db,
        user_id=user_id,
        role="admin",
        auth_version=1,
        auth_method="password",
    )
    await db.commit()
    settings.first_admin_token = ""
    return {"token": token, "refresh_token": refresh, "user_id": user_id}
