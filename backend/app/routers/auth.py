import json
import base64
import hmac
import logging
from fastapi import APIRouter, HTTPException, Depends, Request
from app.database import get_db
from app.models import (
    RegisterRequest, LoginRequest, LoginResponse,
    TotpLoginRequest, TotpSetupRequest, AdminUpgradeRequest,
    SelfRecoveryRequest, RefreshRequest,
)
from app.crypto import (
    hash_password, verify_password, create_jwt, create_refresh_token,
    generate_totp_secret, verify_totp, generate_totp_uri,
    decrypt_admin_master,
)
from app.config import settings
from app.deps import get_current_user, require_admin
from app.rate_limiter import RateLimiter
from app.audit import audit_event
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
    await db.commit()

    token = create_jwt({"sub": str(user_id), "role": "user", "auth_level": "normal", "auth_method": "password"})
    audit_event("register", user_id=user_id, ip=ip, success=True)
    return {"token": token, "user_id": user_id}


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

    token = create_jwt({"sub": str(user["id"]), "role": user["role"], "auth_level": "normal", "auth_method": "password"})
    refresh = create_refresh_token(user["id"], user["role"])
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
    ip = request.client.host if request.client else "unknown"
    users = await db.execute_fetchall("SELECT * FROM users WHERE username = ?", (req.username,))
    if not users:
        audit_event("totp_login", user_id=req.username, ip=ip, success=False, detail="user not found")
        raise HTTPException(401, "Invalid credentials")
    user = dict(users[0])
    if not user["totp_enabled"] or not user["totp_secret"]:
        raise HTTPException(400, "TOTP not enabled")
    if not user.get("is_active", True):
        raise HTTPException(403, "Account disabled")
    if not verify_totp(user["totp_secret"], req.code):
        audit_event("totp_login", user_id=user["id"], ip=ip, success=False, detail="bad code")
        raise HTTPException(401, "Invalid TOTP code")

    token = create_jwt({"sub": str(user["id"]), "role": user["role"], "auth_level": "normal", "auth_method": "totp"})
    audit_event("totp_login", user_id=user["id"], ip=ip, success=True, detail="totp")
    return LoginResponse(
        token=token,
        encrypted_blob=user["encrypted_blob"],
        salt=user["salt"],
        iv=user["iv"],
        role=user["role"],
        totp_enabled=True,
        passkey_enabled=bool(user["passkey_enabled"]),
    )


@router.post("/totp/setup")
async def setup_totp(req: TotpSetupRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    # If TOTP already enabled, require elevated auth to reconfigure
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
        token = create_jwt({
            "sub": str(user["id"]),
            "role": user["role"],
            "auth_level": "elevated",
            "auth_method": user.get("auth_method") or "password",
        })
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

        host = request.headers.get("x-forwarded-host", request.headers.get("host", "localhost"))
        rp_id = host.split(":")[0]
        proto = request.headers.get("x-forwarded-proto", request.url.scheme)
        origin = f"{proto}://{host}"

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
    token = create_jwt({
        "sub": str(user["id"]),
        "role": "admin",
        "auth_level": "elevated",
        "auth_method": req.method,
        "auth_methods": methods,
    })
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

    host = request.headers.get("x-forwarded-host", request.headers.get("host", "localhost"))
    rp_id = host.split(":")[0]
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

    # Reset: update encrypted blob, salt, iv; clear recovery key
    await db.execute(
        "UPDATE users SET encrypted_blob = ?, salt = ?, iv = ?, encrypted_recovery_key = NULL WHERE id = ?",
        (req.new_encrypted_blob, req.salt, req.iv, user_row["id"]),
    )
    await db.commit()
    audit_event("recovery", user_id=user_row["id"], ip=ip, success=True, detail="password reset via recovery key")
    return {"ok": True}


@router.post("/refresh")
async def refresh_token(req: RefreshRequest, request: Request, db: aiosqlite.Connection = Depends(get_db)):
    """Exchange a valid refresh token for a new access token."""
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
    user = await db.execute_fetchall("SELECT id, role FROM users WHERE id = ?", (int(user_id),))
    if not user:
        raise HTTPException(401, "User not found")

    user = dict(user[0])
    new_token = create_jwt({
        "sub": str(user["id"]),
        "role": user["role"],
        "auth_level": "normal",
        "auth_method": "refresh",
    })
    audit_event("token_refresh", user_id=user["id"], ip=ip, success=True)
    return {"token": new_token}
