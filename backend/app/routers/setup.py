from fastapi import APIRouter, HTTPException
from app.database import get_db
from app.crypto import hash_password, generate_first_admin_token
from app.models import SetupInitRequest
from app.config import settings

router = APIRouter()


@router.get("/status")
async def setup_status():
    from app.database import get_db as gdb
    db = await gdb()
    admins = await db.execute_fetchall("SELECT id FROM users WHERE role = 'admin' AND totp_enabled = 1 AND passkey_enabled = 1")
    return {"setup_complete": len(admins) > 0}


@router.post("/init")
async def init_admin(req: SetupInitRequest):
    if not settings.first_admin_token:
        raise HTTPException(400, "No setup token configured")
    if req.token != settings.first_admin_token:
        raise HTTPException(403, "Invalid setup token")

    db = await get_db()
    existing = await db.execute_fetchall("SELECT id FROM users WHERE role = 'admin'")
    if existing:
        raise HTTPException(400, "Admin already exists")

    pw_hash = hash_password(req.password)
    cursor = await db.execute(
        """INSERT INTO users (username, password_hash, role, encrypted_blob, salt, iv)
           VALUES (?, ?, 'admin', ?, ?, ?)""",
        (req.username, pw_hash, req.encrypted_blob, req.salt, req.iv),
    )
    await db.commit()

    from app.crypto import create_jwt
    token = create_jwt({
        "sub": str(cursor.lastrowid),
        "role": "admin",
        "auth_level": "normal",
        "auth_method": "password",
    })
    return {"token": token, "user_id": cursor.lastrowid}
