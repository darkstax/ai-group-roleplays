import json
import base64
import hmac
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Depends, Request
from app.database import get_db
from app.models import (
    RegisterRequest, LoginRequest, LoginResponse,
    TotpLoginRequest, TotpSetupRequest, AdminUpgradeRequest,
    SelfRecoveryRequest, RefreshRequest,
)
from app.crypto import (
    hash_password, verify_password, create_access_token, create_refresh_token,
    generate_totp_secret, verify_totp, generate_totp_uri,
    decrypt_admin_master,
)
from app.config import settings
from app.deps import get_current_user, require_admin
from app.rate_limiter import RateLimiter
from app.audit import audit_event
from app.services.account_recovery import reset_encrypted_account
from app.services.auth_sessions import (
    issue_session_tokens,
    store_refresh_token,
    revoke_refresh_family,
    mark_refresh_rotated,
    mark_refresh_reused,
)
import aiosqlite

from webauthn import verify_authentication_response, generate_authentication_options
from webauthn.helpers import options_to_json
from webauthn.helpers.structs import (
    PublicKeyCredentialDescriptor,
    UserVerificationRequirement,
)

logger = logging.getLogger("uvicorn.error")

router = APIRouter()

# Rate limiters: 10 requests per 60 seconds per IP
_login_rl = RateLimiter(times=10, window_seconds=60)
_register_rl = RateLimiter(times=10, window_seconds=60)
_totp_rl = RateLimiter(times=10, window_seconds=60)
_recovery_rl = RateLimiter(times=10, window_seconds=60)

# Elevation challenge store — auth.py manages its own passkey elevation flow independently
_elevation_challenges: dict[str, bytes] = {}  # key: f"elevate:{user_id}"


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _b64url_decode(s: str) -> bytes:
    """Decode base64url with or without padding."""
    s = s.rstrip("=")
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


@router.post("/register")
async def register(req: RegisterRequest, request: Request, db: aiosqlite.Connection = Depends(get_db), _rl: None = Depends(_register_rl.depends)):
    ip = request.client.host if request.client else "unknown"
    # Atomic invite code claim — prevents TOCTOU race on concurrent registrations
    existing = await db.execute_fetchall("SELECT id FROM users WHERE username = ?", (req.username,))
    if existing:
        audit_event("register", user_id=req.username, ip=ip, success=False, detail="username taken")
        raise HTTPException(400, "Username already taken")

    pw_hash = hash_password(req.password)
    cursor = await db.execute(
        """INSERT INTO users (username, password_hash, encrypted_blob, salt, iv)
           VALUES (?, ?, ?, ?, ?)""",
        (req.username, pw_hash, req.encrypted_blob, req.salt, req.iv),
    )
    user_id = cursor.lastrowid

    # Atomic claim: UPDATE with WHERE checks is atomic under SQLite serialization
    claim_cursor = await db.execute(
        "UPDATE invite_codes SET is_used = 1, used_by = ? WHERE code = ? AND is_used = 0 AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)",
        (user_id, req.invite_code),
    )
    if claim_cursor.rowcount == 0:
        await db.execute("DELETE FROM users WHERE id = ?", (user_id,))
        await db.commit()
        audit_event("register", user_id=req.username, ip=ip, success=False, detail="invalid invite code")
        raise HTTPException(400, "Invalid or expired invite code")
    token, refresh = await issue_session_tokens(
        db,
        user_id=user_id,
        role="user",
        auth_version=1,
        auth_method="password",
    )
    await db.commit()
    audit_event("register", user_id=user_id, ip=ip, success=True)
    return {"token": token, "refresh_token": refresh, "user_id": user_id}


@router.post("/login")
async def login(req: LoginRequest, request: Request, db: aiosqlite.Connection = Depends(get_db), _rl: None = Depends(_login_rl.depends)):
    ip = request.client.host if request.client else "unknown"
    users = await db.execute_fetchall("SELECT * FROM users WHERE username = ?", (req.username,))
    if not users:
        audit_event("login", user_id=req.username, ip=ip, success=False, detail="user not found")
        raise HTTPException(401, "Invalid credentials")
    user = dict(users[0])
    if not user["password_hash"] or not verify_password(req.password, user["password_hash"]):
        audit_event("login", user_id=user["id"], ip=ip, success=False, detail="bad password")
        raise HTTPException(401, "Invalid credentials")

    token, refresh = await issue_session_tokens(
        db,
        user_id=user["id"],
        role=user["role"],
        auth_version=user["auth_version"],
        auth_method="password",
    )
    await db.commit()
    audit_event("login", user_id=user["id"], ip=ip, success=True, detail="password")
    return LoginResponse(
        token=token,
        refresh_token=refresh,
        encrypted_blob=user["encrypted_blob"],
        salt=user["salt"],
        iv=user["iv"],
        role=user["role"],
        totp_enabled=bool(user["totp_enabled"]),
        passkey_enabled=bool(user["passkey_enabled"]),
    )


@router.post("/login/totp")
async def login_totp(req: TotpLoginRequest, request: Request, db: aiosqlite.Connection = Depends(get_db), _rl: None = Depends(_totp_rl.depends)):
    """TOTP-only login for accounts that authenticate directly with an authenticator code."""
    ip = request.client.host if request.client else "unknown"
    users = await db.execute_fetchall("SELECT * FROM users WHERE username = ?", (req.username,))
    if not users:
        audit_event("totp_login", user_id=req.username, ip=ip, success=False, detail="user not found")
        raise HTTPException(401, "Invalid credentials")
    user = dict(users[0])
    if not user["totp_enabled"] or not user["totp_secret"]:
        raise HTTPException(400, "TOTP-only login is not enabled for this account")
    if not user.get("is_active", True):
        raise HTTPException(403, "Account disabled")
    if not verify_totp(user["totp_secret"], req.code):
        audit_event("totp_login", user_id=user["id"], ip=ip, success=False, detail="bad code")
        raise HTTPException(401, "Invalid TOTP code")

    token, refresh = await issue_session_tokens(
        db,
        user_id=user["id"],
        role=user["role"],
        auth_version=user["auth_version"],
        auth_method="totp",
    )
    await db.commit()
    audit_event("totp_login", user_id=user["id"], ip=ip, success=True, detail="totp")
    return LoginResponse(
        token=token,
        refresh_token=refresh,
        encrypted_blob=user["encrypted_blob"],
        salt=user["salt"],
        iv=user["iv"],
        role=user["role"],
        totp_enabled=True,
        passkey_enabled=bool(user["passkey_enabled"]),
    )


@router.post("/totp/setup")
async def setup_totp(req: TotpSetupRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    # TOTP setup is single-factor account login, not a second-step MFA enrollment flow.
    if user.get("totp_enabled"):
        raise HTTPException(400, "TOTP already enabled. Disable it first before reconfiguring.")
    if not verify_totp(req.secret, req.code):
        raise HTTPException(400, "Invalid TOTP code")
    await db.execute("UPDATE users SET totp_secret = ?, totp_enabled = 1 WHERE id = ?", (req.secret, user["id"]))
    await db.commit()
    return {"ok": True}


@router.get("/totp/uri")
async def get_totp_uri(user: dict = Depends(get_current_user)):
    secret = generate_totp_secret()
    uri = generate_totp_uri(secret, user["username"])
    return {"secret": secret, "uri": uri}


@router.get("/totp/qr")
async def get_totp_qr(user: dict = Depends(get_current_user)):
    """Return TOTP setup data with a QR code image (base64 PNG) and a fallback URI."""
    import io, base64 as _b64
    import qrcode
    secret = generate_totp_secret()
    uri = generate_totp_uri(secret, user["username"])

    # Generate QR code as PNG
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=2)
    qr.add_data(uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    qr_base64 = _b64.b64encode(buf.getvalue()).decode()

    return {
        "secret": secret,
        "uri": uri,
        "qr_data_url": f"data:image/png;base64,{qr_base64}",
    }


@router.post("/admin/upgrade")
async def admin_upgrade(
    req: AdminUpgradeRequest,
    request: Request,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    if user["role"] != "admin":
        raise HTTPException(403, "Not an admin")
    if user.get("auth_level") == "elevated":
        token = create_access_token(
            user["id"],
            user["role"],
            user["auth_version"],
            auth_level="elevated",
            auth_method=user.get("auth_method") or "password",
        )
        return {"token": token, "already_elevated": True}

    current_method = user.get("auth_method")
    # Passkey 本身就是强认证（持有+生物识别），允许同方式提权
    if req.method == current_method and req.method != "passkey":
        raise HTTPException(400, "Must use a different factor than login method")

    full_user = await db.execute_fetchall("SELECT * FROM users WHERE id = ?", (user["id"],))
    full_user = dict(full_user[0])

    if req.method == "totp":
        if not full_user["totp_enabled"] or not verify_totp(full_user["totp_secret"], req.code):
            raise HTTPException(401, "Invalid TOTP")
    elif req.method == "password":
        if not req.password or not verify_password(req.password, full_user["password_hash"]):
            raise HTTPException(401, "Invalid password")
    elif req.method == "passkey":
        if not req.passkey_credential:
            raise HTTPException(400, "passkey_credential required")
        expected_challenge = _elevation_challenges.pop(f"elevate:{user['id']}", None)
        if not expected_challenge:
            raise HTTPException(400, "No pending passkey elevation challenge. Request /auth/passkey/elevation/options first.")

        existing_creds = json.loads(full_user.get("passkey_credentials") or "[]")
        if not existing_creds:
            raise HTTPException(400, "No passkey registered")

        cred_data = req.passkey_credential
        raw_id = cred_data.get("rawId", cred_data.get("id", ""))
        if isinstance(raw_id, str):
            try:
                raw_id_bytes = _b64url_decode(raw_id)
            except Exception:
                raw_id_bytes = raw_id.encode()
        else:
            raw_id_bytes = raw_id

        matched_cred = None
        for c in existing_creds:
            try:
                if _b64url_decode(c["credential_id"]) == raw_id_bytes:
                    matched_cred = c
                    break
            except Exception:
                continue

        if not matched_cred:
            raise HTTPException(401, "Credential not found")

        rp_id = settings.get_webauthn_rp_id(request)
        origin = settings.get_public_origin(request)

        try:
            verify_authentication_response(
                credential=cred_data,
                expected_challenge=expected_challenge,
                expected_rp_id=rp_id,
                expected_origin=origin,
                credential_public_key=_b64url_decode(matched_cred["public_key"]),
                credential_current_sign_count=matched_cred.get("sign_count", 0),
            )
        except Exception as e:
            raise HTTPException(401, f"Passkey verification failed: {e}")
    else:
        raise HTTPException(400, "Invalid method")

    methods = [current_method, req.method]
    token = create_access_token(
        user["id"],
        "admin",
        user["auth_version"],
        auth_level="elevated",
        auth_method=req.method,
        auth_methods=methods,
    )
    return {"token": token}


@router.post("/passkey/elevation/options")
async def passkey_elevation_options(
    request: Request,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Generate passkey challenge for admin elevation."""
    full_user = await db.execute_fetchall("SELECT * FROM users WHERE id = ?", (user["id"],))
    full_user = dict(full_user[0])
    existing_creds = json.loads(full_user.get("passkey_credentials") or "[]")
    if not existing_creds:
        raise HTTPException(400, "No passkey registered")

    rp_id = settings.get_webauthn_rp_id(request)
    allow = [
        PublicKeyCredentialDescriptor(id=_b64url_decode(c["credential_id"]))
        for c in existing_creds
    ]

    options = generate_authentication_options(
        rp_id=rp_id,
        allow_credentials=allow,
        user_verification=UserVerificationRequirement.PREFERRED,
    )

    _elevation_challenges[f"elevate:{user['id']}"] = options.challenge
    return json.loads(options_to_json(options))


@router.post("/recovery")
async def self_recovery(req: SelfRecoveryRequest, request: Request, db: aiosqlite.Connection = Depends(get_db), _rl: None = Depends(_recovery_rl.depends)):
    """User provides username + recovery key + new encrypted blob to reset their password."""
    ip = request.client.host if request.client else "unknown"
    if not req.username or not req.recovery_key:
        raise HTTPException(400, "username and recovery_key required")

    users = await db.execute_fetchall(
        "SELECT id, encrypted_recovery_key FROM users WHERE username = ?", (req.username,)
    )
    if not users:
        raise HTTPException(404, "User not found")

    user_row = dict(users[0])
    if not user_row.get("encrypted_recovery_key"):
        raise HTTPException(404, "No recovery key set for this user")

    if not settings.admin_master_key:
        raise HTTPException(500, "Admin master key not configured")

    try:
        stored_key = decrypt_admin_master(user_row["encrypted_recovery_key"], settings.admin_master_key)
    except Exception:
        raise HTTPException(500, "Failed to decrypt recovery key")

    if not hmac.compare_digest(stored_key.encode(), req.recovery_key.encode()):
        audit_event("recovery", user_id=user_row["id"], ip=ip, success=False, detail="bad recovery key")
        raise HTTPException(403, "Invalid recovery key")

    await reset_encrypted_account(
        db,
        user_id=user_row["id"],
        new_password=req.new_password,
        encrypted_blob=req.new_encrypted_blob,
        salt=req.salt,
        iv=req.iv,
    )
    await db.commit()
    audit_event("recovery", user_id=user_row["id"], ip=ip, success=True, detail="password reset via recovery key")
    return {"ok": True, "encrypted_data_cleared": True}


@router.post("/refresh")
async def refresh_token(req: RefreshRequest, request: Request, db: aiosqlite.Connection = Depends(get_db)):
    """Exchange a valid refresh token for a new access token and rotated refresh token."""
    from app.crypto import decode_jwt, JWTError
    ip = request.client.host if request.client else "unknown"
    try:
        payload = decode_jwt(req.refresh_token)
    except JWTError:
        audit_event("token_refresh", ip=ip, success=False, detail="invalid refresh token")
        raise HTTPException(401, "Invalid or expired refresh token")

    if payload.get("type") != "refresh":
        audit_event("token_refresh", ip=ip, success=False, detail="not a refresh token")
        raise HTTPException(401, "Invalid token type")

    user_id = payload.get("sub")
    refresh_jti = payload.get("jti")
    refresh_family = payload.get("family")
    refresh_version = int(payload.get("version") or 0)
    if not user_id or not refresh_jti or not refresh_family or refresh_version < 1:
        audit_event("token_refresh", ip=ip, success=False, detail="refresh token missing lineage")
        raise HTTPException(401, "Invalid refresh token")

    tokens = await db.execute_fetchall(
        """
        SELECT jti, user_id, family_id, token_version, status, expires_at
        FROM refresh_tokens
        WHERE jti = ?
        """,
        (refresh_jti,),
    )
    if not tokens:
        audit_event("token_refresh", user_id=user_id, ip=ip, success=False, detail="refresh token not tracked")
        raise HTTPException(401, "Invalid refresh token")

    token_row = dict(tokens[0])
    revoked_at = _utcnow_iso()
    if token_row["family_id"] != refresh_family or int(token_row["token_version"]) != refresh_version:
        await revoke_refresh_family(
            db,
            family_id=token_row["family_id"],
            revoked_at=revoked_at,
            reason="refresh lineage mismatch",
        )
        await db.commit()
        audit_event("token_refresh", user_id=token_row["user_id"], ip=ip, success=False, detail="refresh lineage mismatch")
        raise HTTPException(401, "Invalid refresh token")

    if token_row["status"] != "active":
        await mark_refresh_reused(
            db,
            jti=refresh_jti,
            revoked_at=revoked_at,
            reason="refresh token reuse detected",
        )
        await revoke_refresh_family(
            db,
            family_id=refresh_family,
            revoked_at=revoked_at,
            reason="refresh token reuse detected",
        )
        await db.commit()
        audit_event("token_refresh", user_id=token_row["user_id"], ip=ip, success=False, detail="refresh token reuse detected")
        raise HTTPException(401, "Refresh token already used or revoked")

    expires_at = datetime.fromisoformat(str(token_row["expires_at"]))
    if expires_at <= datetime.now(timezone.utc):
        await db.execute(
            """
            UPDATE refresh_tokens
            SET status = 'revoked',
                revoked_at = COALESCE(revoked_at, ?),
                revocation_reason = COALESCE(revocation_reason, 'refresh token expired')
            WHERE jti = ?
            """,
            (revoked_at, refresh_jti),
        )
        await db.commit()
        audit_event("token_refresh", user_id=token_row["user_id"], ip=ip, success=False, detail="refresh token expired in store")
        raise HTTPException(401, "Invalid or expired refresh token")

    user = await db.execute_fetchall(
        "SELECT id, role, auth_version FROM users WHERE id = ?", (int(user_id),)
    )
    if not user:
        await db.execute(
            """
            UPDATE refresh_tokens
            SET status = 'revoked',
                revoked_at = COALESCE(revoked_at, ?),
                revocation_reason = COALESCE(revocation_reason, 'user not found')
            WHERE family_id = ?
            """,
            (revoked_at, refresh_family),
        )
        await db.commit()
        raise HTTPException(401, "User not found")

    user = dict(user[0])
    try:
        refresh_auth_version = int(payload.get("auth_version", 1))
    except (TypeError, ValueError):
        refresh_auth_version = 0
    if refresh_auth_version != int(user["auth_version"]):
        await revoke_refresh_family(
            db,
            family_id=refresh_family,
            revoked_at=revoked_at,
            reason="authentication version changed",
        )
        await db.commit()
        audit_event(
            "token_refresh",
            user_id=user["id"],
            ip=ip,
            success=False,
            detail="authentication version changed",
        )
        raise HTTPException(401, "Refresh token has been revoked")

    original_auth_method = str(payload.get("auth_method") or "password")
    new_token = create_access_token(
        user["id"], user["role"], user["auth_version"], auth_method=original_auth_method
    )
    new_refresh, new_jti, new_family, new_version, new_expires_at = create_refresh_token(
        user["id"],
        user["role"],
        user["auth_version"],
        auth_method=original_auth_method,
        family_id=refresh_family,
        token_version=refresh_version + 1,
    )
    await mark_refresh_rotated(
        db,
        jti=refresh_jti,
        replaced_by_jti=new_jti,
        rotated_at=revoked_at,
    )
    await store_refresh_token(
        db,
        user_id=user["id"],
        jti=new_jti,
        family_id=new_family,
        token_version=new_version,
        expires_at=new_expires_at,
    )
    await db.commit()
    audit_event("token_refresh", user_id=user["id"], ip=ip, success=True)
    return {"token": new_token, "refresh_token": new_refresh}


@router.post("/logout")
async def logout(req: RefreshRequest, request: Request, db: aiosqlite.Connection = Depends(get_db)):
    from app.crypto import decode_jwt, JWTError

    ip = request.client.host if request.client else "unknown"
    try:
        payload = decode_jwt(req.refresh_token)
    except JWTError:
        audit_event("logout", ip=ip, success=False, detail="invalid refresh token")
        raise HTTPException(401, "Invalid or expired refresh token")

    if payload.get("type") != "refresh" or not payload.get("jti") or not payload.get("family"):
        audit_event("logout", ip=ip, success=False, detail="invalid refresh token type")
        raise HTTPException(401, "Invalid refresh token")

    revoked_at = _utcnow_iso()
    await revoke_refresh_family(
        db,
        family_id=payload["family"],
        revoked_at=revoked_at,
        reason="logout",
    )
    await db.commit()
    audit_event("logout", user_id=payload.get("sub"), ip=ip, success=True)
    return {"ok": True}
