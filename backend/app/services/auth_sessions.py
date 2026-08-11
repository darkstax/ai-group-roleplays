from datetime import datetime

import aiosqlite

from app.crypto import create_access_token, create_refresh_token


async def issue_session_tokens(
    db: aiosqlite.Connection,
    *,
    user_id: int,
    role: str,
    auth_version: int,
    auth_method: str,
) -> tuple[str, str]:
    """Issue and persist a normal access/refresh session inside the caller's transaction."""
    access_token = create_access_token(
        user_id,
        role,
        auth_version,
        auth_method=auth_method,
    )
    refresh_token, jti, family_id, token_version, expires_at = create_refresh_token(
        user_id,
        role,
        auth_version,
        auth_method=auth_method,
    )
    await store_refresh_token(
        db,
        user_id=user_id,
        jti=jti,
        family_id=family_id,
        token_version=token_version,
        expires_at=expires_at,
    )
    return access_token, refresh_token


async def store_refresh_token(
    db: aiosqlite.Connection,
    *,
    user_id: int,
    jti: str,
    family_id: str,
    token_version: int,
    expires_at: datetime,
) -> None:
    await db.execute(
        """
        INSERT INTO refresh_tokens (jti, user_id, family_id, token_version, status, expires_at)
        VALUES (?, ?, ?, ?, 'active', ?)
        """,
        (jti, user_id, family_id, token_version, expires_at.isoformat()),
    )


async def revoke_user_refresh_tokens(
    db: aiosqlite.Connection,
    *,
    user_id: int,
    reason: str,
) -> None:
    await db.execute(
        """
        UPDATE refresh_tokens
        SET status = CASE WHEN status = 'reused' THEN status ELSE 'revoked' END,
            revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP),
            revocation_reason = COALESCE(revocation_reason, ?)
        WHERE user_id = ? AND status NOT IN ('revoked', 'reused')
        """,
        (reason, user_id),
    )


async def revoke_refresh_family(
    db: aiosqlite.Connection,
    *,
    family_id: str,
    revoked_at: str,
    reason: str,
) -> None:
    """Revoke every token in a refresh family, keeping reused rows marked as-is."""
    await db.execute(
        """
        UPDATE refresh_tokens
        SET status = CASE WHEN status = 'reused' THEN status ELSE 'revoked' END,
            revoked_at = COALESCE(revoked_at, ?),
            revocation_reason = COALESCE(revocation_reason, ?)
        WHERE family_id = ? AND status != 'revoked'
        """,
        (revoked_at, reason, family_id),
    )


async def mark_refresh_rotated(
    db: aiosqlite.Connection,
    *,
    jti: str,
    replaced_by_jti: str,
    rotated_at: str,
) -> None:
    """Mark the consumed refresh token as rotated, only while it is still active."""
    await db.execute(
        """
        UPDATE refresh_tokens
        SET status = 'rotated',
            rotated_at = ?,
            last_used_at = ?,
            replaced_by_jti = ?
        WHERE jti = ? AND status = 'active'
        """,
        (rotated_at, rotated_at, replaced_by_jti, jti),
    )


async def mark_refresh_reused(
    db: aiosqlite.Connection,
    *,
    jti: str,
    revoked_at: str,
    reason: str,
) -> None:
    """Flag a token whose reuse was detected; already-revoked rows stay revoked."""
    await db.execute(
        """
        UPDATE refresh_tokens
        SET status = CASE WHEN status = 'revoked' THEN status ELSE 'reused' END,
            revoked_at = COALESCE(revoked_at, ?),
            revocation_reason = COALESCE(revocation_reason, ?)
        WHERE jti = ?
        """,
        (revoked_at, reason, jti),
    )
