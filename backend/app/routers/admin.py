from fastapi import APIRouter, Depends, HTTPException
from app.deps import require_admin_elevated
from app.models import InviteCreateRequest, RecoveryResetRequest
from app.database import get_db
from app.crypto import encrypt_admin_master, decrypt_admin_master, generate_recovery_key
import hmac
from app.config import settings
from app.services.account_recovery import reset_encrypted_account
import secrets
import aiosqlite

router = APIRouter()


@router.post("/invites")
async def create_invite(req: InviteCreateRequest, admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    code = secrets.token_urlsafe(16)
    days = int(req.expires_in_days)
    await db.execute(
        "INSERT INTO invite_codes (code, expires_at) VALUES (?, datetime('now', ? || ' days'))",
        (code, str(days)),
    )
    await db.commit()
    return {"code": code}


@router.get("/invites")
async def list_invites(admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        """SELECT ic.*, u.username as used_by_name
           FROM invite_codes ic LEFT JOIN users u ON ic.used_by = u.id
           ORDER BY ic.created_at DESC"""
    )
    return [dict(r) for r in rows]


@router.get("/users")
async def list_users(admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        "SELECT id, username, role, totp_enabled, passkey_enabled, created_at FROM users ORDER BY created_at ASC"
    )
    return [dict(r) for r in rows]


@router.post("/users/{user_id}/recovery-key")
async def generate_user_recovery_key(user_id: int, admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    if not settings.admin_master_key:
        raise HTTPException(500, "Admin master key not configured")

    users = await db.execute_fetchall("SELECT id FROM users WHERE id = ?", (user_id,))
    if not users:
        raise HTTPException(404, "User not found")

    recovery_key = generate_recovery_key()
    encrypted_key = encrypt_admin_master(recovery_key, settings.admin_master_key)

    await db.execute("UPDATE users SET encrypted_recovery_key = ? WHERE id = ?", (encrypted_key, user_id))
    await db.commit()

    return {"recovery_key": recovery_key, "note": "Give this key to the user via a secure channel. It will be invalidated after use."}


@router.post("/users/{user_id}/reset-with-recovery")
async def reset_with_recovery(
    user_id: int,
    req: RecoveryResetRequest,
    admin: dict = Depends(require_admin_elevated),
    db: aiosqlite.Connection = Depends(get_db),
):
    """User provides recovery key + new encrypted blob to reset their password."""
    if not req.recovery_key:
        raise HTTPException(400, "recovery_key required")

    users = await db.execute_fetchall("SELECT encrypted_recovery_key FROM users WHERE id = ?", (user_id,))
    if not users or not users[0]["encrypted_recovery_key"]:
        raise HTTPException(404, "No recovery key set for this user")

    if not settings.admin_master_key:
        raise HTTPException(500, "Admin master key not configured")

    stored_encrypted = users[0]["encrypted_recovery_key"]
    try:
        stored_key = decrypt_admin_master(stored_encrypted, settings.admin_master_key)
    except Exception:
        raise HTTPException(500, "Failed to decrypt recovery key")

    if not hmac.compare_digest(stored_key.encode(), req.recovery_key.encode()):
        raise HTTPException(403, "Invalid recovery key")

    await reset_encrypted_account(
        db,
        user_id=user_id,
        new_password=req.new_password,
        encrypted_blob=req.new_encrypted_blob,
        salt=req.salt,
        iv=req.iv,
    )
    await db.commit()
    return {"ok": True, "note": "Password and encrypted data reset."}
