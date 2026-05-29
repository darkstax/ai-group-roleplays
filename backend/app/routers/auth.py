from fastapi import APIRouter, HTTPException, Depends
from app.database import get_db
from app.models import (
    RegisterRequest, LoginRequest, LoginResponse,
    TotpLoginRequest, TotpSetupRequest, AdminUpgradeRequest,
)
from app.crypto import (
    hash_password, verify_password, create_jwt,
    generate_totp_secret, verify_totp, generate_totp_uri,
)
from app.deps import get_current_user, require_admin
import aiosqlite

router = APIRouter()


@router.post("/register")
async def register(req: RegisterRequest, db: aiosqlite.Connection = Depends(get_db)):
    codes = await db.execute_fetchall(
        "SELECT id FROM invite_codes WHERE code = ? AND is_used = 0 AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)",
        (req.invite_code,),
    )
    if not codes:
        raise HTTPException(400, "Invalid or expired invite code")

    existing = await db.execute_fetchall("SELECT id FROM users WHERE username = ?", (req.username,))
    if existing:
        raise HTTPException(400, "Username already taken")

    pw_hash = hash_password(req.password)
    cursor = await db.execute(
        """INSERT INTO users (username, password_hash, encrypted_blob, salt, iv)
           VALUES (?, ?, ?, ?, ?)""",
        (req.username, pw_hash, req.encrypted_blob, req.salt, req.iv),
    )
    await db.execute("UPDATE invite_codes SET is_used = 1, used_by = ? WHERE id = ?", (cursor.lastrowid, codes[0]["id"]))
    await db.commit()

    token = create_jwt({"sub": str(cursor.lastrowid), "role": "user", "auth_level": "normal", "auth_method": "password"})
    return {"token": token, "user_id": cursor.lastrowid}


@router.post("/login")
async def login(req: LoginRequest, db: aiosqlite.Connection = Depends(get_db)):
    users = await db.execute_fetchall("SELECT * FROM users WHERE username = ?", (req.username,))
    if not users:
        raise HTTPException(401, "Invalid credentials")
    user = dict(users[0])
    if not user["password_hash"] or not verify_password(req.password, user["password_hash"]):
        raise HTTPException(401, "Invalid credentials")

    token = create_jwt({"sub": str(user["id"]), "role": user["role"], "auth_level": "normal", "auth_method": "password"})
    return LoginResponse(
        token=token,
        encrypted_blob=user["encrypted_blob"],
        salt=user["salt"],
        iv=user["iv"],
        role=user["role"],
        totp_enabled=bool(user["totp_enabled"]),
        passkey_enabled=bool(user["passkey_enabled"]),
    )


@router.post("/login/totp")
async def login_totp(req: TotpLoginRequest, db: aiosqlite.Connection = Depends(get_db)):
    users = await db.execute_fetchall("SELECT * FROM users WHERE username = ?", (req.username,))
    if not users:
        raise HTTPException(401, "Invalid credentials")
    user = dict(users[0])
    if not user["totp_enabled"] or not user["totp_secret"]:
        raise HTTPException(400, "TOTP not enabled")
    if not verify_totp(user["totp_secret"], req.code):
        raise HTTPException(401, "Invalid TOTP code")

    token = create_jwt({"sub": str(user["id"]), "role": user["role"], "auth_level": "normal", "auth_method": "totp"})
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


@router.post("/admin/upgrade")
async def admin_upgrade(req: AdminUpgradeRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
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
    if req.method == current_method:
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
        raise HTTPException(501, "Passkey verification not yet implemented")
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
