import aiosqlite

from app.crypto import hash_password
from app.services.auth_sessions import revoke_user_refresh_tokens


async def reset_encrypted_account(
    db: aiosqlite.Connection,
    *,
    user_id: int,
    new_password: str,
    encrypted_blob: str,
    salt: str,
    iv: str,
) -> None:
    """Replace the user's encryption root and remove data encrypted by the old root."""
    await db.execute(
        "DELETE FROM messages WHERE room_id IN (SELECT id FROM rooms WHERE user_id = ?)",
        (user_id,),
    )
    await db.execute("DELETE FROM rooms WHERE user_id = ?", (user_id,))
    await revoke_user_refresh_tokens(db, user_id=user_id, reason="account_recovery")
    await db.execute(
        """
        UPDATE users
        SET password_hash = ?, encrypted_blob = ?, salt = ?, iv = ?,
            encrypted_recovery_key = NULL,
            totp_secret = NULL,
            totp_enabled = 0,
            passkey_credentials = '[]',
            passkey_enabled = 0,
            passkey_only_enabled = 0,
            passkey_encrypted_blob_key = NULL,
            ssh_public_keys = '[]',
            auth_version = auth_version + 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (hash_password(new_password), encrypted_blob, salt, iv, user_id),
    )
