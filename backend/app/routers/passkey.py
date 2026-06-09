"""
WebAuthn/Passkey registration and authentication endpoints.

Uses the `webauthn` library (v2.x) for FIDO2 server-side operations.
Challenges are stored in-memory — single-process only, lost on restart (acceptable for this app).
"""
import json
import base64
import time
import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from app.deps import get_current_user
from app.database import get_db
from app.crypto import create_jwt, encrypt_blob_key_for_passkey, decrypt_blob_key_for_passkey
from app.models import PasskeyLoginVerifyRequest
from app.config import settings
from app.rate_limiter import RateLimiter
import aiosqlite

from webauthn import (
    generate_registration_options,
    verify_registration_response,
    generate_authentication_options,
    verify_authentication_response,
)
from webauthn.helpers import options_to_json
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    ResidentKeyRequirement,
    UserVerificationRequirement,
    PublicKeyCredentialDescriptor,
)

logger = logging.getLogger("uvicorn.error")

router = APIRouter()

# In-memory challenge store with TTL (server restart clears — acceptable for this app)
_CHALLENGE_TTL = 300  # 5 minutes
_CHALLENGE_MAX_SIZE = 5000
_pending_challenges: dict[str, tuple[bytes, float]] = {}  # key -> (challenge, expire_ts)
_passkey_login_rl = RateLimiter(times=10, window_seconds=60)


def _set_challenge(key: str, challenge: bytes) -> None:
    """Store a challenge with TTL. Evict expired entries if store is full."""
    now = time.monotonic()
    # Evict expired entries
    expired = [k for k, (_, exp) in _pending_challenges.items() if exp < now]
    for k in expired:
        del _pending_challenges[k]
    # Reject if still over limit
    if len(_pending_challenges) >= _CHALLENGE_MAX_SIZE:
        logger.error("Challenge store full (%d entries), rejecting new challenge", _CHALLENGE_MAX_SIZE)
        raise HTTPException(503, "Challenge store full, try again later")
    _pending_challenges[key] = (challenge, now + _CHALLENGE_TTL)


def _pop_challenge(key: str) -> bytes | None:
    """Retrieve and remove a challenge. Returns None if missing or expired."""
    entry = _pending_challenges.pop(key, None)
    if entry is None:
        return None
    challenge, expire_ts = entry
    if time.monotonic() > expire_ts:
        return None
    return challenge


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(s: str) -> bytes:
    """Decode base64url with or without padding."""
    s = s.rstrip("=")
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def _get_origin(request: Request) -> str:
    """Derive the expected origin from the request."""
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("x-forwarded-host", request.headers.get("host", "localhost"))
    return f"{proto}://{host}"


@router.post("/passkey/register/options")
async def passkey_register_options(
    request: Request,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Generate WebAuthn registration options for an authenticated user."""
    rp_id = request.headers.get("host", "localhost").split(":")[0]

    # Load existing credentials to exclude them
    existing_creds = json.loads(user.get("passkey_credentials") or "[]")
    exclude = [
        PublicKeyCredentialDescriptor(id=_b64url_decode(c["credential_id"]))
        for c in existing_creds
    ]

    options = generate_registration_options(
        rp_id=rp_id,
        rp_name="AI Group Roleplays",
        user_name=user["username"],
        user_id=str(user["id"]).encode(),
        user_display_name=user["username"],
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED,
            user_verification=UserVerificationRequirement.PREFERRED,
        ),
        exclude_credentials=exclude if exclude else None,
    )

    _set_challenge(f"reg:{user['id']}", options.challenge)

    return json.loads(options_to_json(options))


@router.post("/passkey/register/verify")
async def passkey_register_verify(
    request: Request,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Verify passkey registration response and store the credential."""
    challenge_key = f"reg:{user['id']}"
    expected_challenge = _pop_challenge(challenge_key)
    if not expected_challenge:
        raise HTTPException(400, "No pending registration challenge")

    body = await request.json()
    rp_id = request.headers.get("host", "localhost").split(":")[0]
    origin = _get_origin(request)

    try:
        verification = verify_registration_response(
            credential=body,
            expected_challenge=expected_challenge,
            expected_rp_id=rp_id,
            expected_origin=origin,
        )
    except Exception as e:
        logger.error("Passkey registration verification failed: %s", e)
        raise HTTPException(400, f"Registration verification failed: {e}")

    # Store credential
    credential_id = _b64url_encode(verification.credential_id)
    new_cred = {
        "credential_id": credential_id,
        "public_key": _b64url_encode(verification.credential_public_key),
        "sign_count": verification.sign_count,
    }

    existing_creds = json.loads(user.get("passkey_credentials") or "[]")
    existing_creds.append(new_cred)

    await db.execute(
        "UPDATE users SET passkey_credentials = ?, passkey_enabled = 1 WHERE id = ?",
        (json.dumps(existing_creds), user["id"]),
    )
    await db.commit()

    return {"ok": True, "credential_id": credential_id}


@router.post("/passkey/login/options")
async def passkey_login_options(
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
    _rl: None = Depends(_passkey_login_rl.depends),
):
    """Generate WebAuthn authentication options.

    If username is provided, restrict to that user's credentials.
    If username is empty/absent, return all passkey credentials (usernameless flow).
    """
    body = await request.json()
    username = body.get("username", "").strip()

    rp_id = request.headers.get("host", "localhost").split(":")[0]

    if username:
        # Original flow: restrict to this user's credentials
        users = await db.execute_fetchall("SELECT * FROM users WHERE username = ?", (username,))
        if not users:
            options = generate_authentication_options(rp_id=rp_id)
            return json.loads(options_to_json(options))

        user = dict(users[0])
        existing_creds = json.loads(user.get("passkey_credentials") or "[]")
        allow = [
            PublicKeyCredentialDescriptor(id=_b64url_decode(c["credential_id"]))
            for c in existing_creds
        ] if existing_creds else None

        options = generate_authentication_options(
            rp_id=rp_id,
            allow_credentials=allow,
            user_verification=UserVerificationRequirement.PREFERRED,
        )
        _set_challenge(f"auth:{username}", options.challenge)
        return json.loads(options_to_json(options))
    else:
        # Usernameless flow: return ALL passkey credentials so browser can pick
        all_users = await db.execute_fetchall(
            "SELECT id, username, passkey_credentials FROM users WHERE passkey_enabled = 1"
        )
        all_creds = []
        for u in all_users:
            creds = json.loads(u["passkey_credentials"] or "[]")
            for c in creds:
                all_creds.append(PublicKeyCredentialDescriptor(id=_b64url_decode(c["credential_id"])))

        options = generate_authentication_options(
            rp_id=rp_id,
            allow_credentials=all_creds if all_creds else None,
            user_verification=UserVerificationRequirement.PREFERRED,
        )
        _set_challenge("auth:", options.challenge)
        return json.loads(options_to_json(options))


@router.post("/passkey/login/verify")
async def passkey_login_verify(
    req: PasskeyLoginVerifyRequest,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
):
    """Verify passkey authentication and return JWT.

    Supports both username-based and usernameless flows.
    """
    # Find the user and matching credential
    cred_data = req.credential
    raw_id = cred_data.get("rawId", cred_data.get("id", ""))
    if isinstance(raw_id, str):
        try:
            raw_id_bytes = _b64url_decode(raw_id)
        except Exception:
            raw_id_bytes = raw_id.encode()
    else:
        raw_id_bytes = raw_id

    matched_cred = None
    user = None

    if req.username:
        # Username-based flow
        expected_challenge = _pop_challenge(f"auth:{req.username}")
        if not expected_challenge:
            raise HTTPException(400, "No pending authentication challenge")

        users = await db.execute_fetchall("SELECT * FROM users WHERE username = ?", (req.username,))
        if not users:
            raise HTTPException(401, "Invalid credentials")

        user = dict(users[0])
        existing_creds = json.loads(user.get("passkey_credentials") or "[]")

        for c in existing_creds:
            try:
                stored_bytes = _b64url_decode(c["credential_id"])
                if stored_bytes == raw_id_bytes:
                    matched_cred = c
                    break
            except Exception:
                continue
    else:
        # Usernameless flow: search all users
        expected_challenge = _pop_challenge("auth:")
        if not expected_challenge:
            raise HTTPException(400, "No pending authentication challenge")

        all_users = await db.execute_fetchall(
            "SELECT * FROM users WHERE passkey_enabled = 1"
        )
        for u in all_users:
            creds = json.loads(u["passkey_credentials"] or "[]")
            for c in creds:
                try:
                    stored_bytes = _b64url_decode(c["credential_id"])
                    if stored_bytes == raw_id_bytes:
                        matched_cred = c
                        user = dict(u)
                        break
                except Exception:
                    continue
            if matched_cred:
                break

    if not matched_cred or not user:
        raise HTTPException(401, "Credential not found")

    # Re-fetch complete user data to ensure we have all fields
    full_user_rows = await db.execute_fetchall("SELECT * FROM users WHERE id = ?", (user["id"],))
    if not full_user_rows:
        raise HTTPException(401, "User not found")
    user = dict(full_user_rows[0])
    existing_creds = json.loads(user.get("passkey_credentials") or "[]")

    rp_id = request.headers.get("host", "localhost").split(":")[0]
    origin = _get_origin(request)

    try:
        verification = verify_authentication_response(
            credential=cred_data,
            expected_challenge=expected_challenge,
            expected_rp_id=rp_id,
            expected_origin=origin,
            credential_public_key=_b64url_decode(matched_cred["public_key"]),
            credential_current_sign_count=matched_cred.get("sign_count", 0),
        )
    except Exception as e:
        logger.error("Passkey authentication verification failed: %s", e)
        raise HTTPException(401, f"Authentication failed: {e}")

    # Update sign count
    matched_cred["sign_count"] = verification.new_sign_count
    await db.execute(
        "UPDATE users SET passkey_credentials = ? WHERE id = ?",
        (json.dumps(existing_creds), user["id"]),
    )
    await db.commit()

    token = create_jwt({
        "sub": str(user["id"]),
        "role": user["role"],
        "auth_level": "normal",
        "auth_method": "passkey",
    })
    result = {
        "token": token,
        "user_id": user["id"],
        "role": user["role"],
        "totp_enabled": bool(user["totp_enabled"]),
        "passkey_enabled": bool(user["passkey_enabled"]),
        "passkey_only": bool(user.get("passkey_only_enabled")),
        "encrypted_blob": user["encrypted_blob"],
        "salt": user["salt"],
        "iv": user["iv"],
    }

    # If passkey-only mode is enabled, include the decrypted blob key
    if user.get("passkey_only_enabled") and user.get("passkey_encrypted_blob_key"):
        try:
            blob_key = decrypt_blob_key_for_passkey(
                user["passkey_encrypted_blob_key"], user["id"], settings.secret_key
            )
            result["blob_key"] = blob_key
        except Exception as e:
            logger.error("Failed to decrypt blob key for user %d: %s", user["id"], e)

    return result


@router.post("/passkey-only/enable")
async def enable_passkey_only(
    request: Request,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Enable passkey-only login."""
    body = await request.json()
    blob_key = body.get("blob_key", "")
    if not blob_key:
        raise HTTPException(400, "blob_key required (base64 of the raw AES key)")

    existing_creds = json.loads(user.get("passkey_credentials") or "[]")
    if not existing_creds:
        raise HTTPException(400, "Register a passkey first")

    encrypted_key = encrypt_blob_key_for_passkey(blob_key, user["id"], settings.secret_key)
    await db.execute(
        "UPDATE users SET passkey_only_enabled = 1, passkey_encrypted_blob_key = ? WHERE id = ?",
        (encrypted_key, user["id"]),
    )
    await db.commit()
    return {"ok": True}


@router.post("/passkey-only/disable")
async def disable_passkey_only(
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Disable passkey-only login."""
    await db.execute(
        "UPDATE users SET passkey_only_enabled = 0, passkey_encrypted_blob_key = '' WHERE id = ?",
        (user["id"],),
    )
    await db.commit()
    return {"ok": True}
