from pydantic import BaseModel, Field
from typing import Optional


# Auth
class RegisterRequest(BaseModel):
    username: str
    password: str = Field(min_length=8, max_length=128)
    invite_code: str
    encrypted_blob: str
    salt: str
    iv: str


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    token: str
    refresh_token: Optional[str] = None
    encrypted_blob: str
    salt: str
    iv: str
    role: str
    totp_enabled: bool
    passkey_enabled: bool


class TotpLoginRequest(BaseModel):
    username: str
    code: str


class TotpSetupRequest(BaseModel):
    secret: str
    code: str


class RefreshRequest(BaseModel):
    refresh_token: str


class AdminUpgradeRequest(BaseModel):
    method: str  # "totp" | "passkey" | "password"
    code: Optional[str] = None
    password: Optional[str] = None
    passkey_credential: Optional[dict] = None


# Users
class BlobUpdateRequest(BaseModel):
    encrypted_blob: str
    salt: str
    iv: str


class PasswordChangeRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8, max_length=128)
    new_encrypted_blob: str
    salt: str
    iv: str


class PasskeyLoginVerifyRequest(BaseModel):
    username: str = ""
    credential: dict
    user_id: Optional[int] = None


# Rooms
class RoomCreateRequest(BaseModel):
    name: str
    encrypted_config: str
    config_iv: str


class RoomUpdateRequest(BaseModel):
    name: Optional[str] = None
    encrypted_config: Optional[str] = None
    config_iv: Optional[str] = None


class MessageCreateRequest(BaseModel):
    content: str
    iv: str
    speaker: str = "用户"
    role: str = "user"


class MessageUpdateRequest(BaseModel):
    content: str
    iv: str


class RoomResponse(BaseModel):
    id: int
    user_id: int
    name: str
    encrypted_config: str
    config_iv: str
    created_at: str
    updated_at: str


class MessageResponse(BaseModel):
    id: int
    room_id: int
    role: str
    speaker: str
    content: str
    iv: str
    created_at: str


# Admin
class InviteCreateRequest(BaseModel):
    expires_in_days: int = Field(default=7, ge=1, le=365)


class RecoveryRequest(BaseModel):
    user_id: int


class RecoveryResetRequest(BaseModel):
    recovery_key: str
    new_password: str = Field(min_length=8, max_length=128)
    new_encrypted_blob: str
    salt: str
    iv: str


class SelfRecoveryRequest(BaseModel):
    username: str
    recovery_key: str
    new_password: str = Field(min_length=8, max_length=128)
    new_encrypted_blob: str
    salt: str
    iv: str


# SSH Auth
class SSHRegisterRequest(BaseModel):
    key_content: str  # Full SSH public key string, e.g. "ssh-ed25519 AAAA..."

class SSHChallengeRequest(BaseModel):
    fingerprint: str

class SSHVerifyRequest(BaseModel):
    fingerprint: str
    signature: str  # base64-encoded signature


# Setup
class SetupInitRequest(BaseModel):
    token: str
    username: str
    password: str = Field(min_length=8, max_length=128)
    encrypted_blob: str
    salt: str
    iv: str


# Provider model fetch
class ModelFetchRequest(BaseModel):
    base_url: str
    api_key: str


# Frontend deploy
class FrontendStatusResponse(BaseModel):
    file_count: int
    total_size_mb: float
    last_modified: Optional[str] = None
    files: list[str] = Field(default_factory=list)
    release_id: Optional[str] = None
    rollback_available: bool = False


class FrontendDeployResponse(BaseModel):
    ok: bool
    file_count: int
    total_size_mb: float
    release_id: str
    rollback_available: bool
