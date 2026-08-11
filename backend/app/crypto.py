import bcrypt
import jwt
import pyotp
import base64
import secrets
import hashlib
from uuid import uuid4
from datetime import datetime, timedelta, timezone
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from app.config import settings


class JWTError(Exception):
    pass


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_jwt(payload: dict) -> str:
    data = {**payload, "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)}
    return jwt.encode(data, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(
    user_id: int,
    role: str,
    auth_version: int,
    *,
    auth_level: str = "normal",
    auth_method: str,
    auth_methods: list[str] | None = None,
) -> str:
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "auth_version": auth_version,
        "auth_level": auth_level,
        "auth_method": auth_method,
    }
    if auth_methods is not None:
        payload["auth_methods"] = auth_methods
    return create_jwt(payload)


def create_refresh_token(
    user_id: int,
    role: str,
    auth_version: int = 1,
    *,
    auth_method: str = "password",
    family_id: str | None = None,
    token_version: int = 1,
) -> tuple[str, str, str, int, datetime]:
    """Create a long-lived refresh token with a unique token identifier."""
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.jwt_refresh_expire_days)
    token_jti = str(uuid4())
    token_family = family_id or str(uuid4())
    data = {
        "sub": str(user_id),
        "role": role,
        "type": "refresh",
        "jti": token_jti,
        "family": token_family,
        "version": token_version,
        "auth_version": auth_version,
        "auth_method": auth_method,
        "exp": expires_at,
    }
    token = jwt.encode(data, settings.secret_key, algorithm=settings.jwt_algorithm)
    return token, token_jti, token_family, token_version, expires_at


def decode_jwt(token: str) -> dict:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.InvalidTokenError as e:
        raise JWTError(str(e))


def encrypt_admin_master(plaintext: str, master_key: str) -> str:
    """Encrypt data with the admin master key (AES-256-GCM)."""
    key = hashlib.sha256(master_key.encode()).digest()
    aesgcm = AESGCM(key)
    nonce = secrets.token_bytes(12)
    ct = aesgcm.encrypt(nonce, plaintext.encode(), None)
    return base64.b64encode(nonce + ct).decode()


def decrypt_admin_master(encrypted: str, master_key: str) -> str:
    """Decrypt data with the admin master key."""
    key = hashlib.sha256(master_key.encode()).digest()
    raw = base64.b64decode(encrypted)
    nonce, ct = raw[:12], raw[12:]
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, ct, None).decode()


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def verify_totp(secret: str, code: str) -> bool:
    totp = pyotp.TOTP(secret)
    return totp.verify(code, valid_window=1)


def generate_totp_uri(secret: str, username: str) -> str:
    totp = pyotp.TOTP(secret)
    return totp.provisioning_uri(name=username, issuer_name=settings.app_name)


def generate_recovery_key() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip("=")


def generate_first_admin_token() -> str:
    return secrets.token_urlsafe(32)


def encrypt_blob_key_for_passkey(blob_key: str, user_id: int, server_secret: str) -> str:
    """Encrypt the client's AES blob key with a server-derived key for passkey-only login.

    Uses PBKDF2(server_secret, f'user-{user_id}') to derive a per-user AES-256 key.
    The server stores the encrypted blob key; after passkey login it can decrypt and
    return it so the client unlocks its data without a password.
    """
    import struct
    dk = hashlib.pbkdf2_hmac("sha256", server_secret.encode(), f"user-{user_id}".encode(), 100_000, dklen=32)
    aesgcm = AESGCM(dk)
    nonce = secrets.token_bytes(12)
    ct = aesgcm.encrypt(nonce, blob_key.encode(), None)
    return base64.b64encode(nonce + ct).decode()


def decrypt_blob_key_for_passkey(encrypted: str, user_id: int, server_secret: str) -> str:
    """Decrypt the server-side stored blob key."""
    dk = hashlib.pbkdf2_hmac("sha256", server_secret.encode(), f"user-{user_id}".encode(), 100_000, dklen=32)
    raw = base64.b64decode(encrypted)
    nonce, ct = raw[:12], raw[12:]
    aesgcm = AESGCM(dk)
    return aesgcm.decrypt(nonce, ct, None).decode()
