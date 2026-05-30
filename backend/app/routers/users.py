from fastapi import APIRouter, Depends, HTTPException
from app.deps import get_current_user
from app.models import BlobUpdateRequest, PasswordChangeRequest
from app.crypto import hash_password, verify_password
from app.database import get_db
import aiosqlite

router = APIRouter()


@router.get("/me")
async def get_me(user: dict = Depends(get_current_user)):
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "totp_enabled": bool(user["totp_enabled"]),
        "passkey_enabled": bool(user["passkey_enabled"]),
        "passkey_only_enabled": bool(user.get("passkey_only_enabled")),
    }


@router.get("/me/blob")
async def get_blob(user: dict = Depends(get_current_user)):
    return {
        "encrypted_blob": user["encrypted_blob"],
        "salt": user["salt"],
        "iv": user["iv"],
    }


@router.put("/me/blob")
async def update_blob(req: BlobUpdateRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    await db.execute(
        "UPDATE users SET encrypted_blob = ?, salt = ?, iv = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (req.encrypted_blob, req.salt, req.iv, user["id"]),
    )
    await db.commit()
    return {"ok": True}


@router.post("/me/change-password")
async def change_password(req: PasswordChangeRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    full_user = await db.execute_fetchall("SELECT password_hash FROM users WHERE id = ?", (user["id"],))
    if not full_user or not verify_password(req.old_password, full_user[0]["password_hash"]):
        raise HTTPException(401, "Invalid current password")

    await db.execute(
        "UPDATE users SET password_hash = ?, encrypted_blob = ?, salt = ?, iv = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (hash_password(req.new_password), req.new_encrypted_blob, req.salt, req.iv, user["id"]),
    )
    await db.commit()
    return {"ok": True}
