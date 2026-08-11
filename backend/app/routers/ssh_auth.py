"""SSH key authentication endpoints for admin debug access."""
import base64
import json
import secrets
import time
import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from app.deps import get_current_user
from app.database import get_db
from app.models import SSHRegisterRequest, SSHChallengeRequest, SSHVerifyRequest
from app.ssh_verify import parse_ssh_public_key, compute_fingerprint, verify_ssh_signature
from app.crypto import create_access_token
from app.rate_limiter import RateLimiter
from app.audit import audit_event
import aiosqlite

logger = logging.getLogger("uvicorn.error")
router = APIRouter()
_ssh_challenges: dict[str, dict] = {}
_CHALLENGE_TTL = 60  # seconds
_CHALLENGE_MAX_SIZE = 5000
_ssh_challenge_rl = RateLimiter(times=10, window_seconds=60)


def _evict_expired_challenges() -> None:
    """Remove expired SSH challenges. Reject if store is full."""
    now = time.time()
    expired = [k for k, v in _ssh_challenges.items() if now - v["created_at"] > _CHALLENGE_TTL]
    for k in expired:
        del _ssh_challenges[k]
    if len(_ssh_challenges) >= _CHALLENGE_MAX_SIZE:
        raise HTTPException(503, "Challenge store full, try again later")


@router.post("/ssh/register")
async def register_ssh_key(
    req: SSHRegisterRequest,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    if user["role"] != "admin":
        raise HTTPException(403, "SSH key auth is admin-only")

    public_key = parse_ssh_public_key(req.key_content)
    if public_key is None:
        raise HTTPException(400, "Invalid SSH public key. Supported: ssh-ed25519, ssh-rsa")

    fingerprint = compute_fingerprint(req.key_content)
    if not fingerprint:
        raise HTTPException(400, "Could not compute fingerprint")

    keys = json.loads(user.get("ssh_public_keys") or "[]")
    for k in keys:
        if k["fingerprint"] == fingerprint:
            raise HTTPException(409, "Key already registered")

    keys.append({"key_content": req.key_content.strip(), "fingerprint": fingerprint})
    await db.execute("UPDATE users SET ssh_public_keys = ? WHERE id = ?", (json.dumps(keys), user["id"]))
    await db.commit()
    return {"ok": True, "fingerprint": fingerprint}


@router.get("/ssh/keys")
async def list_ssh_keys(user: dict = Depends(get_current_user)):
    keys = json.loads(user.get("ssh_public_keys") or "[]")
    return [{"fingerprint": k["fingerprint"], "key_type": k["key_content"].split()[0]} for k in keys]


@router.delete("/ssh/keys/{fingerprint}")
async def delete_ssh_key(
    fingerprint: str,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    keys = json.loads(user.get("ssh_public_keys") or "[]")
    new_keys = [k for k in keys if k["fingerprint"] != fingerprint]
    if len(new_keys) == len(keys):
        raise HTTPException(404, "Key not found")
    await db.execute("UPDATE users SET ssh_public_keys = ? WHERE id = ?", (json.dumps(new_keys), user["id"]))
    await db.commit()
    return {"ok": True}


@router.post("/ssh/challenge")
async def ssh_challenge(req: SSHChallengeRequest, request: Request, db: aiosqlite.Connection = Depends(get_db), _rl: None = Depends(_ssh_challenge_rl.depends)):
    # Find user by fingerprint match (LIKE on JSON column avoids full-scan-per-key)
    all_users = await db.execute_fetchall(
        "SELECT id, ssh_public_keys FROM users WHERE ssh_public_keys LIKE ?",
        (f"%{req.fingerprint}%",)
    )
    target_user = None
    for u in all_users:
        keys = json.loads(u["ssh_public_keys"] or "[]")
        for k in keys:
            if k["fingerprint"] == req.fingerprint:
                target_user = dict(u)
                break
        if target_user:
            break

    if not target_user:
        raise HTTPException(404, "Key not found")

    nonce = secrets.token_bytes(32)
    _evict_expired_challenges()
    _ssh_challenges[req.fingerprint] = {
        "challenge": nonce,
        "user_id": target_user["id"],
        "created_at": time.time(),
    }
    return {"challenge": base64.b64encode(nonce).decode()}


@router.post("/ssh/verify")
async def ssh_verify(req: SSHVerifyRequest, db: aiosqlite.Connection = Depends(get_db)):
    pending = _ssh_challenges.pop(req.fingerprint, None)
    if not pending:
        raise HTTPException(400, "No pending challenge for this fingerprint")
    if time.time() - pending["created_at"] > _CHALLENGE_TTL:
        raise HTTPException(400, "Challenge expired")

    user_rows = await db.execute_fetchall("SELECT * FROM users WHERE id = ?", (pending["user_id"],))
    if not user_rows:
        raise HTTPException(401, "User not found")

    user = dict(user_rows[0])
    keys = json.loads(user.get("ssh_public_keys") or "[]")
    key_content = None
    for k in keys:
        if k["fingerprint"] == req.fingerprint:
            key_content = k["key_content"]
            break

    if not key_content:
        raise HTTPException(401, "Key not found")

    try:
        sig_bytes = base64.b64decode(req.signature, validate=True)
    except Exception:
        raise HTTPException(400, "Invalid base64 signature")
    if len(sig_bytes) > 16 * 1024:
        raise HTTPException(400, "Signature payload is too large")

    if not verify_ssh_signature(key_content, pending["challenge"], sig_bytes):
        raise HTTPException(401, "Signature verification failed")

    token = create_access_token(
        user["id"],
        user["role"],
        user["auth_version"],
        auth_level="elevated",
        auth_method="ssh_key",
        auth_methods=["ssh_key"],
    )

    return {"token": token, "user_id": user["id"], "role": user["role"], "auth_level": "elevated"}
