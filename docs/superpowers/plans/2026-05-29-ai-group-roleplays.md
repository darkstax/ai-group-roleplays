# AI Group Roleplays Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a multi-AI group chat roleplay platform with encrypted user data, three-factor admin auth, and a relay engine where multiple AI characters take turns speaking in a shared chat.

**Architecture:** Single Docker container running FastAPI backend + Vue 3 SPA (built static files served by FastAPI). SQLite for storage. All user-sensitive data (API keys, chat content, character cards, world books) encrypted client-side with PBKDF2 + AES-256-GCM. AI calls relayed server-side via OpenAI-compatible API.

**Tech Stack:** Python 3.12, FastAPI, SQLite (aiosqlite), Vue 3, Vite, Element Plus, Tailwind CSS, JWT (PyJWT), bcrypt, pyotp, webauthn, httpx

**Spec:** `docs/superpowers/specs/2026-05-29-ai-group-roleplays-design.md`

---

## File Structure

```
AI_Group_Roleplays/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                    # FastAPI app, mount static, CORS, lifespan
│   │   ├── config.py                  # Settings via pydantic-settings
│   │   ├── database.py                # SQLite connection pool, init tables
│   │   ├── models.py                  # Pydantic request/response models
│   │   ├── crypto.py                  # Server-side crypto (bcrypt, JWT, TOTP, admin master key)
│   │   ├── deps.py                    # FastAPI dependencies (get_current_user, require_admin, etc.)
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py                # POST /register, /login, /login/totp, /login/passkey, /admin/setup
│   │   │   ├── users.py               # GET/PUT /api/users/me/blob, /api/users/me/password
│   │   │   ├── providers.py           # GET /api/providers
│   │   │   ├── rooms.py               # CRUD /api/rooms, /api/rooms/{id}/messages
│   │   │   ├── relay.py               # POST /api/rooms/{id}/relay (SSE)
│   │   │   ├── admin.py               # /api/admin/invites, /api/admin/users, /api/admin/recovery
│   │   │   └── setup.py               # GET /api/setup/status, POST /api/setup/init
│   │   └── services/
│   │       ├── __init__.py
│   │       ├── relay_engine.py        # Core relay logic: build messages, call AI, stream
│   │       └── ai_client.py           # httpx-based OpenAI-compatible API caller
│   ├── config/
│   │   └── providers.json             # Default API provider definitions
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py                # Shared fixtures (test client, test DB)
│   │   ├── test_crypto.py
│   │   ├── test_auth.py
│   │   ├── test_rooms.py
│   │   ├── test_relay_engine.py
│   │   └── test_ai_client.py
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── main.ts
│   │   ├── App.vue
│   │   ├── router/
│   │   │   └── index.ts
│   │   ├── stores/
│   │   │   ├── auth.ts                # Auth state, JWT, login/logout
│   │   │   └── crypto.ts              # Key derivation, encrypt/decrypt, session key management
│   │   ├── composables/
│   │   │   ├── useApi.ts              # HTTP client with JWT header injection
│   │   │   └── useRelay.ts            # SSE connection for relay stream
│   │   ├── views/
│   │   │   ├── LoginView.vue
│   │   │   ├── RegisterView.vue
│   │   │   ├── SetupView.vue          # First admin setup
│   │   │   ├── DashboardView.vue
│   │   │   ├── RoomsView.vue          # Room list
│   │   │   ├── ChatView.vue           # Chat interface
│   │   │   ├── RoomSettingsView.vue
│   │   │   ├── CharactersView.vue     # Character card library
│   │   │   ├── WorldBooksView.vue     # World book library
│   │   │   ├── ProvidersView.vue      # API key configuration
│   │   │   ├── AccountView.vue        # Personal settings + security
│   │   │   ├── AdminInvitesView.vue
│   │   │   └── AdminUsersView.vue
│   │   └── components/
│   │       ├── AppLayout.vue          # Sidebar + header + main area
│   │       ├── ChatBubble.vue
│   │       ├── CharacterCard.vue
│   │       ├── WorldBookEditor.vue
│   │       ├── TotpSetup.vue
│   │       ├── PasskeySetup.vue
│   │       └── AdminUpgradeDialog.vue # Second-factor verification
│   ├── index.html
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   └── tsconfig.json
├── docker-compose.yml
├── nginx/
│   └── chat.example.com.conf
└── docs/
    ├── superpowers/specs/2026-05-29-ai-group-roleplays-design.md
    └── superpowers/plans/2026-05-29-ai-group-roleplays.md
```

---

## Phase 1: Backend Foundation

### Task 1: Project Scaffolding

**Files:**
- Create: `backend/requirements.txt`
- Create: `backend/app/__init__.py`
- Create: `backend/app/config.py`
- Create: `backend/app/database.py`
- Create: `backend/app/main.py`
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/conftest.py`

- [ ] **Step 1: Create requirements.txt**

```
fastapi==0.115.12
uvicorn[standard]==0.34.2
aiosqlite==0.21.0
pydantic-settings==2.9.1
PyJWT==2.10.1
bcrypt==4.3.0
pyotp==2.9.0
webauthn==2.5.2
httpx==0.28.1
pytest==8.4.0
pytest-asyncio==1.0.0
httpx-sse==0.4.0
```

- [ ] **Step 2: Create config.py**

```python
from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    app_name: str = "AI Group Roleplays"
    database_url: str = "sqlite+aiosqlite:///./data/chat.db"
    database_path: str = "data/chat.db"
    secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120
    admin_master_key: str = ""  # Set via env var for encrypting recovery keys
    providers_config: str = "config/providers.json"
    first_admin_token: str = ""  # One-time setup token, generated on first run

    class Config:
        env_file = ".env"


settings = Settings()
```

- [ ] **Step 3: Create database.py**

```python
import aiosqlite
from app.config import settings
from pathlib import Path

_db: aiosqlite.Connection | None = None


async def get_db() -> aiosqlite.Connection:
    global _db
    if _db is None:
        Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
        _db = await aiosqlite.connect(settings.database_path)
        _db.row_factory = aiosqlite.Row
        await _db.execute("PRAGMA journal_mode=WAL")
        await _db.execute("PRAGMA foreign_keys=ON")
    return _db


async def init_db():
    db = await get_db()
    await db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT,
            role TEXT DEFAULT 'user',
            totp_secret TEXT,
            totp_enabled INTEGER DEFAULT 0,
            passkey_credentials TEXT DEFAULT '[]',
            passkey_enabled INTEGER DEFAULT 0,
            encrypted_blob TEXT NOT NULL DEFAULT '{}',
            salt TEXT NOT NULL,
            iv TEXT NOT NULL,
            encrypted_recovery_key TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS invite_codes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            used_by INTEGER REFERENCES users(id),
            is_used INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            name TEXT NOT NULL,
            encrypted_config TEXT NOT NULL,
            config_iv TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id INTEGER NOT NULL REFERENCES rooms(id),
            role TEXT NOT NULL,
            speaker TEXT NOT NULL,
            content TEXT NOT NULL,
            iv TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_messages_room_id ON messages(room_id);
    """)
    await db.commit()


async def close_db():
    global _db
    if _db:
        await _db.close()
        _db = None
```

- [ ] **Step 4: Create main.py**

```python
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.database import init_db, close_db
from app.config import settings
from app.routers import auth, users, providers, rooms, relay, admin, setup


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await close_db()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.include_router(setup.router, prefix="/api/setup", tags=["setup"])
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(providers.router, prefix="/api/providers", tags=["providers"])
app.include_router(rooms.router, prefix="/api/rooms", tags=["rooms"])
app.include_router(relay.router, prefix="/api/rooms", tags=["relay"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])

# Serve Vue SPA static files
frontend_dist = Path(__file__).parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        file_path = frontend_dist / full_path
        if file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(frontend_dist / "index.html")
```

- [ ] **Step 5: Create router __init__.py stubs**

Create empty `backend/app/routers/__init__.py` and `backend/app/services/__init__.py`.

Create minimal router stubs for each router file (`auth.py`, `users.py`, `providers.py`, `rooms.py`, `relay.py`, `admin.py`, `setup.py`) with just:

```python
from fastapi import APIRouter
router = APIRouter()
```

- [ ] **Step 6: Create conftest.py**

```python
import pytest
import asyncio
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import get_db, init_db, close_db
import aiosqlite
import tempfile
from pathlib import Path


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def test_db(tmp_path):
    db_path = str(tmp_path / "test.db")
    db = await aiosqlite.connect(db_path)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA foreign_keys=ON")

    # Create tables
    await db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT,
            role TEXT DEFAULT 'user',
            totp_secret TEXT,
            totp_enabled INTEGER DEFAULT 0,
            passkey_credentials TEXT DEFAULT '[]',
            passkey_enabled INTEGER DEFAULT 0,
            encrypted_blob TEXT NOT NULL DEFAULT '{}',
            salt TEXT NOT NULL,
            iv TEXT NOT NULL,
            encrypted_recovery_key TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS invite_codes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            used_by INTEGER REFERENCES users(id),
            is_used INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            name TEXT NOT NULL,
            encrypted_config TEXT NOT NULL,
            config_iv TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id INTEGER NOT NULL REFERENCES rooms(id),
            role TEXT NOT NULL,
            speaker TEXT NOT NULL,
            content TEXT NOT NULL,
            iv TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_messages_room_id ON messages(room_id);
    """)
    await db.commit()

    async def override_get_db():
        return db

    app.dependency_overrides[get_db] = override_get_db
    yield db
    await db.close()
    app.dependency_overrides.clear()


@pytest.fixture
async def client(test_db):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
```

- [ ] **Step 7: Verify the app starts**

Run: `cd backend && python -c "from app.main import app; print('OK')"`
Expected: `OK`

- [ ] **Step 8: Commit**

```bash
git add backend/
git commit -m "feat: project scaffolding with FastAPI, SQLite, and test infrastructure"
```

---

### Task 2: Server-Side Crypto Service

**Files:**
- Create: `backend/app/crypto.py`
- Create: `backend/tests/test_crypto.py`

- [ ] **Step 1: Write tests for crypto.py**

```python
# backend/tests/test_crypto.py
import pytest
from app.crypto import (
    hash_password, verify_password,
    create_jwt, decode_jwt,
    encrypt_admin_master, decrypt_admin_master,
    generate_recovery_key, generate_first_admin_token,
)


def test_hash_and_verify_password():
    pw = "my-secure-password"
    hashed = hash_password(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("wrong", hashed) is False


def test_jwt_create_and_decode():
    payload = {"sub": "1", "role": "user", "auth_level": "normal", "auth_method": "password"}
    token = create_jwt(payload)
    decoded = decode_jwt(token)
    assert decoded["sub"] == "1"
    assert decoded["role"] == "user"
    assert decoded["auth_level"] == "normal"
    assert "exp" in decoded


def test_jwt_invalid_token():
    from app.crypto import JWTError
    with pytest.raises(JWTError):
        decode_jwt("invalid.token.here")


def test_encrypt_decrypt_admin_master():
    master_key = "test-master-key-32bytes!!!!!!!!!!"
    plaintext = "my-recovery-key-data"
    encrypted = encrypt_admin_master(plaintext, master_key)
    assert encrypted != plaintext
    decrypted = decrypt_admin_master(encrypted, master_key)
    assert decrypted == plaintext


def test_generate_recovery_key():
    key = generate_recovery_key()
    assert isinstance(key, str)
    assert len(key) == 43  # base64url of 32 bytes


def test_generate_first_admin_token():
    token = generate_first_admin_token()
    assert isinstance(token, str)
    assert len(token) > 20
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && python -m pytest tests/test_crypto.py -v`
Expected: FAIL (module not found)

- [ ] **Step 3: Implement crypto.py**

```python
# backend/app/crypto.py
import bcrypt
import jwt
import pyotp
import base64
import secrets
import hashlib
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && python -m pytest tests/test_crypto.py -v`
Expected: All 6 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/crypto.py backend/tests/test_crypto.py
git commit -m "feat: server-side crypto service (bcrypt, JWT, TOTP, AES-GCM)"
```

---

### Task 3: Auth Dependencies (deps.py)

**Files:**
- Create: `backend/app/deps.py`

- [ ] **Step 1: Implement deps.py**

```python
# backend/app/deps.py
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.crypto import decode_jwt, JWTError
from app.database import get_db
import aiosqlite

bearer_scheme = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: aiosqlite.Connection = Depends(get_db),
) -> dict:
    try:
        payload = decode_jwt(credentials.credentials)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user = await db.execute_fetchall("SELECT * FROM users WHERE id = ?", (int(payload["sub"]),))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return {**dict(user[0]), "auth_level": payload.get("auth_level", "normal"), "auth_method": payload.get("auth_method")}


def require_admin_elevated(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not an admin")
    if user.get("auth_level") != "elevated":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Elevated auth required")
    return user


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not an admin")
    return user
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/deps.py
git commit -m "feat: auth dependencies (get_current_user, require_admin)"
```

---

### Task 4: Pydantic Models

**Files:**
- Create: `backend/app/models.py`

- [ ] **Step 1: Implement models.py**

```python
# backend/app/models.py
from pydantic import BaseModel
from typing import Optional


# Auth
class RegisterRequest(BaseModel):
    username: str
    password: str
    invite_code: str
    encrypted_blob: str
    salt: str
    iv: str


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    token: str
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


class AdminUpgradeRequest(BaseModel):
    method: str  # "totp" | "passkey" | "password"
    code: Optional[str] = None  # TOTP code
    password: Optional[str] = None


# Users
class BlobUpdateRequest(BaseModel):
    encrypted_blob: str
    salt: str
    iv: str


class PasswordChangeRequest(BaseModel):
    old_password: str
    new_encrypted_blob: str
    salt: str
    iv: str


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
    expires_in_days: int = 7


class RecoveryRequest(BaseModel):
    user_id: int


class RecoveryResetRequest(BaseModel):
    recovery_key: str
    new_encrypted_blob: str
    salt: str
    iv: str


# Setup
class SetupInitRequest(BaseModel):
    token: str
    username: str
    password: str
    encrypted_blob: str
    salt: str
    iv: str
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/models.py
git commit -m "feat: Pydantic request/response models"
```

---

### Task 5: Default Providers Config

**Files:**
- Create: `backend/config/providers.json`

- [ ] **Step 1: Create providers.json**

```json
{
  "providers": [
    {
      "id": "deepseek",
      "name": "DeepSeek",
      "base_url": "https://api.deepseek.com/v1",
      "models": [
        {"id": "deepseek-chat", "name": "DeepSeek V3"},
        {"id": "deepseek-reasoner", "name": "DeepSeek R1"}
      ]
    },
    {
      "id": "zhipu",
      "name": "智谱 AI",
      "base_url": "https://open.bigmodel.cn/api/paas/v4",
      "models": [
        {"id": "glm-4-flash", "name": "GLM-4 Flash"},
        {"id": "glm-4-plus", "name": "GLM-4 Plus"}
      ]
    },
    {
      "id": "mimo",
      "name": "MIMO",
      "base_url": "https://api.mimo.ai/v1",
      "models": [
        {"id": "mimo-7b", "name": "MIMO 7B"}
      ]
    },
    {
      "id": "bailian",
      "name": "阿里云百炼",
      "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
      "models": [
        {"id": "qwen-plus", "name": "通义千问 Plus"},
        {"id": "qwen-turbo", "name": "通义千问 Turbo"},
        {"id": "qwen-max", "name": "通义千问 Max"}
      ]
    }
  ]
}
```

- [ ] **Step 2: Commit**

```bash
git add backend/config/
git commit -m "feat: default API provider config (DeepSeek, Zhipu, MIMO, Bailian)"
```

---

### Task 6: Setup & Auth Routers

**Files:**
- Modify: `backend/app/routers/setup.py`
- Modify: `backend/app/routers/auth.py`
- Modify: `backend/app/main.py` (generate first_admin_token on startup if not set)

This is the largest backend task. It covers: first admin setup, invite-code registration, password login, TOTP login, admin upgrade.

- [ ] **Step 1: Implement setup.py router**

```python
# backend/app/routers/setup.py
from fastapi import APIRouter, HTTPException
from app.database import get_db
from app.crypto import hash_password, generate_first_admin_token
from app.models import SetupInitRequest
from app.config import settings

router = APIRouter()


@router.get("/status")
async def setup_status():
    from app.database import get_db as gdb
    db = await gdb()
    admins = await db.execute_fetchall("SELECT id FROM users WHERE role = 'admin' AND totp_enabled = 1 AND passkey_enabled = 1")
    return {"setup_complete": len(admins) > 0}


@router.post("/init")
async def init_admin(req: SetupInitRequest):
    if not settings.first_admin_token:
        raise HTTPException(400, "No setup token configured")
    if req.token != settings.first_admin_token:
        raise HTTPException(403, "Invalid setup token")

    db = await get_db()
    existing = await db.execute_fetchall("SELECT id FROM users WHERE role = 'admin'")
    if existing:
        raise HTTPException(400, "Admin already exists")

    pw_hash = hash_password(req.password)
    cursor = await db.execute(
        """INSERT INTO users (username, password_hash, role, encrypted_blob, salt, iv)
           VALUES (?, ?, 'admin', ?, ?, ?)""",
        (req.username, pw_hash, req.encrypted_blob, req.salt, req.iv),
    )
    await db.commit()

    from app.crypto import create_jwt
    token = create_jwt({
        "sub": str(cursor.lastrowid),
        "role": "admin",
        "auth_level": "normal",
        "auth_method": "password",
    })
    return {"token": token, "user_id": cursor.lastrowid}
```

- [ ] **Step 2: Implement auth.py router**

```python
# backend/app/routers/auth.py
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
    # Verify invite code
    codes = await db.execute_fetchall(
        "SELECT id FROM invite_codes WHERE code = ? AND is_used = 0 AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)",
        (req.invite_code,),
    )
    if not codes:
        raise HTTPException(400, "Invalid or expired invite code")

    # Check username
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
        return {"token": user, "already_elevated": True}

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
        "auth_methods": methods,
    })
    return {"token": token}
```

- [ ] **Step 3: Update main.py to generate first_admin_token on startup**

Add to `main.py` before the `lifespan` function:

```python
import secrets as _secrets

# Auto-generate first admin token if not set
if not settings.first_admin_token:
    settings.first_admin_token = _secrets.token_urlsafe(32)
    print(f"\n{'='*60}")
    print(f"  First admin setup token: {settings.first_admin_token}")
    print(f"  Setup URL: http://<your-ip>:8000/setup?token={settings.first_admin_token}")
    print(f"{'='*60}\n")
```

- [ ] **Step 4: Commit**

```bash
git add backend/app/routers/setup.py backend/app/routers/auth.py backend/app/main.py
git commit -m "feat: auth router (register, login, TOTP, admin upgrade) and first-admin setup"
```

---

### Task 7: Users & Providers Routers

**Files:**
- Modify: `backend/app/routers/users.py`
- Modify: `backend/app/routers/providers.py`

- [ ] **Step 1: Implement users.py**

```python
# backend/app/routers/users.py
from fastapi import APIRouter, Depends, HTTPException
from app.deps import get_current_user
from app.models import BlobUpdateRequest, PasswordChangeRequest
from app.crypto import hash_password, verify_password, encrypt_admin_master, generate_recovery_key
from app.database import get_db
from app.config import settings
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

    new_hash = hash_password(req.old_password)  # Re-hash (bcrypt is non-deterministic, still valid)
    await db.execute(
        "UPDATE users SET encrypted_blob = ?, salt = ?, iv = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (req.new_encrypted_blob, req.salt, req.iv, user["id"]),
    )
    await db.commit()
    return {"ok": True}


@router.get("/me")
async def get_me(user: dict = Depends(get_current_user)):
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "totp_enabled": bool(user["totp_enabled"]),
        "passkey_enabled": bool(user["passkey_enabled"]),
    }
```

- [ ] **Step 2: Implement providers.py**

```python
# backend/app/routers/providers.py
from fastapi import APIRouter
from app.config import settings
import json

router = APIRouter()


@router.get("")
async def list_providers():
    with open(settings.providers_config, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data
```

- [ ] **Step 3: Commit**

```bash
git add backend/app/routers/users.py backend/app/routers/providers.py
git commit -m "feat: users router (blob CRUD, password change) and providers router"
```

---

### Task 8: Rooms & Messages Router

**Files:**
- Modify: `backend/app/routers/rooms.py`

- [ ] **Step 1: Implement rooms.py**

```python
# backend/app/routers/rooms.py
from fastapi import APIRouter, Depends, HTTPException
from app.deps import get_current_user
from app.models import RoomCreateRequest, RoomUpdateRequest, MessageCreateRequest
from app.database import get_db
import aiosqlite

router = APIRouter()


@router.get("")
async def list_rooms(user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        "SELECT id, name, created_at, updated_at FROM rooms WHERE user_id = ? ORDER BY updated_at DESC",
        (user["id"],),
    )
    return [dict(r) for r in rows]


@router.post("")
async def create_room(req: RoomCreateRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    cursor = await db.execute(
        "INSERT INTO rooms (user_id, name, encrypted_config, config_iv) VALUES (?, ?, ?, ?)",
        (user["id"], req.name, req.encrypted_config, req.config_iv),
    )
    await db.commit()
    return {"id": cursor.lastrowid}


@router.get("/{room_id}")
async def get_room(room_id: int, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        "SELECT * FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"])
    )
    if not rows:
        raise HTTPException(404, "Room not found")
    return dict(rows[0])


@router.put("/{room_id}")
async def update_room(room_id: int, req: RoomUpdateRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"]))
    if not rows:
        raise HTTPException(404, "Room not found")
    if req.name:
        await db.execute("UPDATE rooms SET name = ? WHERE id = ?", (req.name, room_id))
    if req.encrypted_config:
        await db.execute("UPDATE rooms SET encrypted_config = ?, config_iv = ? WHERE id = ?", (req.encrypted_config, req.config_iv, room_id))
    await db.execute("UPDATE rooms SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", (room_id,))
    await db.commit()
    return {"ok": True}


@router.delete("/{room_id}")
async def delete_room(room_id: int, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"]))
    if not rows:
        raise HTTPException(404, "Room not found")
    await db.execute("DELETE FROM messages WHERE room_id = ?", (room_id,))
    await db.execute("DELETE FROM rooms WHERE id = ?", (room_id,))
    await db.commit()
    return {"ok": True}


# Messages
@router.get("/{room_id}/messages")
async def list_messages(room_id: int, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"]))
    if not rows:
        raise HTTPException(404, "Room not found")
    msgs = await db.execute_fetchall(
        "SELECT * FROM messages WHERE room_id = ? ORDER BY created_at ASC", (room_id,)
    )
    return [dict(m) for m in msgs]


@router.post("/{room_id}/messages")
async def create_message(room_id: int, req: MessageCreateRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"]))
    if not rows:
        raise HTTPException(404, "Room not found")
    cursor = await db.execute(
        "INSERT INTO messages (room_id, role, speaker, content, iv) VALUES (?, 'user', ?, ?, ?)",
        (room_id, req.speaker, req.content, req.iv),
    )
    await db.commit()
    return {"id": cursor.lastrowid}
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/routers/rooms.py
git commit -m "feat: rooms and messages CRUD router"
```

---

### Task 9: AI Client Service

**Files:**
- Create: `backend/app/services/ai_client.py`
- Create: `backend/tests/test_ai_client.py`

- [ ] **Step 1: Write test for ai_client.py**

```python
# backend/tests/test_ai_client.py
import pytest
from app.services.ai_client import build_request_body


def test_build_request_body():
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello"},
    ]
    body = build_request_body("gpt-4o", messages, stream=True)
    assert body["model"] == "gpt-4o"
    assert body["messages"] == messages
    assert body["stream"] is True


def test_build_request_body_no_stream():
    messages = [{"role": "user", "content": "Hi"}]
    body = build_request_body("deepseek-chat", messages, stream=False)
    assert body["stream"] is False
```

- [ ] **Step 2: Implement ai_client.py**

```python
# backend/app/services/ai_client.py
import httpx
import json
from typing import AsyncIterator


def build_request_body(model: str, messages: list[dict], stream: bool = True) -> dict:
    return {"model": model, "messages": messages, "stream": stream}


async def call_ai_stream(
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict],
    timeout: float = 30.0,
) -> AsyncIterator[str]:
    """Call OpenAI-compatible API with streaming. Yields content deltas."""
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = build_request_body(model, messages, stream=True)

    async with httpx.AsyncClient(timeout=timeout) as client:
        async with client.stream("POST", url, headers=headers, json=body) as response:
            if response.status_code != 200:
                error_body = await response.aread()
                raise httpx.HTTPStatusError(
                    f"AI API error: {response.status_code}",
                    request=response.request,
                    response=response,
                )
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[6:]
                if data.strip() == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                    delta = chunk.get("choices", [{}])[0].get("delta", {})
                    content = delta.get("content", "")
                    if content:
                        yield content
                except json.JSONDecodeError:
                    continue


async def call_ai_sync(
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict],
    timeout: float = 30.0,
) -> str:
    """Call OpenAI-compatible API without streaming. Returns full response."""
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = build_request_body(model, messages, stream=False)

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, headers=headers, json=body)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]
```

- [ ] **Step 3: Run tests**

Run: `cd backend && python -m pytest tests/test_ai_client.py -v`
Expected: 2 tests PASS

- [ ] **Step 4: Commit**

```bash
git add backend/app/services/ai_client.py backend/tests/test_ai_client.py
git commit -m "feat: AI client service (OpenAI-compatible streaming + sync)"
```

---

### Task 10: Relay Engine

**Files:**
- Create: `backend/app/services/relay_engine.py`
- Create: `backend/tests/test_relay_engine.py`
- Modify: `backend/app/routers/relay.py`

This is the core of the entire application.

- [ ] **Step 1: Write tests for relay_engine.py**

```python
# backend/tests/test_relay_engine.py
import pytest
from app.services.relay_engine import build_character_messages, build_system_prompt


def test_build_system_prompt():
    config = {
        "system_prompt": "You are a roleplay AI.",
        "characters": [
            {"id": "a", "name": "Alice", "card": "A friendly girl."},
        ],
    }
    result = build_system_prompt(config, "a")
    assert "You are a roleplay AI." in result
    assert "Alice" in result
    assert "A friendly girl." in result


def test_build_character_messages_basic():
    config = {
        "system_prompt": "Roleplay.",
        "characters": [
            {"id": "a", "name": "Alice", "card": "Friendly."},
            {"id": "b", "name": "Bob", "card": "Shy."},
        ],
    }
    history = [
        {"role": "user", "speaker": "用户", "content": "Hello"},
        {"role": "assistant", "speaker": "Alice", "content": "Hi there!"},
        {"role": "user", "speaker": "用户", "content": "How are you?"},
    ]
    messages = build_character_messages(config, "a", history, max_history=4)
    assert messages[0]["role"] == "system"
    assert "Alice" in messages[0]["content"]
    # Last user message should be present
    user_msgs = [m for m in messages if m["role"] == "user"]
    assert any("How are you?" in m["content"] for m in user_msgs)


def test_build_character_messages_limits_own_history():
    config = {
        "system_prompt": "Roleplay.",
        "characters": [
            {"id": "a", "name": "Alice", "card": "Friendly."},
            {"id": "b", "name": "Bob", "card": "Shy."},
        ],
    }
    # 10 rounds of Alice talking
    history = []
    for i in range(10):
        history.append({"role": "user", "speaker": "用户", "content": f"msg {i}"})
        history.append({"role": "assistant", "speaker": "Alice", "content": f"reply {i}"})

    messages = build_character_messages(config, "a", history, max_history=4)
    assistant_msgs = [m for m in messages if m["role"] == "assistant"]
    assert len(assistant_msgs) <= 4


def test_build_character_messages_others_are_user_role():
    config = {
        "system_prompt": "Roleplay.",
        "characters": [
            {"id": "a", "name": "Alice", "card": "Friendly."},
            {"id": "b", "name": "Bob", "card": "Shy."},
        ],
    }
    history = [
        {"role": "user", "speaker": "用户", "content": "Hello"},
        {"role": "assistant", "speaker": "Bob", "content": "Hi from Bob"},
        {"role": "user", "speaker": "用户", "content": "Continue"},
    ]
    messages = build_character_messages(config, "a", history, max_history=4)
    # Bob's message should appear as user role for Alice
    bob_msgs = [m for m in messages if "Bob" in m.get("content", "") and m["role"] == "user"]
    assert len(bob_msgs) > 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && python -m pytest tests/test_relay_engine.py -v`
Expected: FAIL

- [ ] **Step 3: Implement relay_engine.py**

```python
# backend/app/services/relay_engine.py
import json
from typing import AsyncIterator
from app.services.ai_client import call_ai_stream


def build_system_prompt(room_config: dict, character_id: str) -> str:
    """Build the system prompt for a specific character."""
    base = room_config.get("system_prompt", "")
    char = next((c for c in room_config["characters"] if c["id"] == character_id), None)
    if not char:
        raise ValueError(f"Character {character_id} not found")
    return f"{base}\n\n你扮演：{char['name']}\n角色设定：{char['card']}"


def build_character_messages(
    room_config: dict,
    character_id: str,
    history: list[dict],
    max_history: int = 4,
) -> list[dict]:
    """Build the messages array for calling a specific character's AI."""
    system = build_system_prompt(room_config, character_id)
    messages = [{"role": "system", "content": system}]

    char = next(c for c in room_config["characters"] if c["id"] == character_id)
    char_name = char["name"]

    # Collect own recent assistant messages
    own_history = []
    for msg in history:
        if msg["role"] == "assistant" and msg["speaker"] == char_name:
            own_history.append({"role": "assistant", "content": msg["content"]})

    # Limit to max_history
    if len(own_history) > max_history:
        own_history = own_history[-max_history:]

    messages.extend(own_history)

    # Add all recent messages (user + others) after own history
    for msg in history:
        if msg["speaker"] == char_name:
            continue  # Already included as assistant
        if msg["role"] == "user":
            messages.append({"role": "user", "content": f"【{msg['speaker']}】：{msg['content']}"})
        else:
            # Other AI's messages appear as user role with name tag
            messages.append({"role": "user", "content": f"【{msg['speaker']}】：{msg['content']}"})

    return messages


async def execute_relay(
    room_config: dict,
    history: list[dict],
    api_key: str,
    provider_base_url: str,
    on_token: callable,
    on_turn_done: callable,
    on_error: callable,
) -> list[dict]:
    """Execute one full relay round. Returns list of new messages."""
    relay_order = room_config.get("relay_order", [])
    characters = {c["id"]: c for c in room_config["characters"]}
    max_history = room_config.get("history_depth", 4)
    new_messages = []

    for char_id in relay_order:
        char = characters.get(char_id)
        if not char:
            continue

        model = char.get("model", "deepseek-chat")
        messages = build_character_messages(room_config, char_id, history + new_messages, max_history)

        full_content = ""
        try:
            async for delta in call_ai_stream(provider_base_url, api_key, model, messages):
                full_content += delta
                await on_token({"speaker": char["name"], "delta": delta})

            new_msg = {
                "role": "assistant",
                "speaker": char["name"],
                "content": full_content,
            }
            new_messages.append(new_msg)
            await on_turn_done({"speaker": char["name"]})

        except Exception as e:
            await on_error({"speaker": char["name"], "error": str(e)})
            break  # Stop relay on error

    return new_messages
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && python -m pytest tests/test_relay_engine.py -v`
Expected: All 4 tests PASS

- [ ] **Step 5: Implement relay.py router**

```python
# backend/app/routers/relay.py
import json
import asyncio
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from app.deps import get_current_user
from app.database import get_db
from app.services.relay_engine import execute_relay
import aiosqlite

router = APIRouter()


@router.post("/{room_id}/relay")
async def relay(
    room_id: int,
    request: Request,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    # Verify room ownership
    rooms = await db.execute_fetchall("SELECT * FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"]))
    if not rooms:
        raise HTTPException(404, "Room not found")

    room = dict(rooms[0])

    # Get API key from header
    api_key = request.headers.get("X-Api-Key")
    if not api_key:
        raise HTTPException(400, "X-Api-Key header required")

    # Parse room config (it's encrypted client-side, but for relay we need the decrypted version)
    # The frontend must send the decrypted config in the request body
    body = await request.json()
    room_config = body.get("config")
    if not room_config:
        raise HTTPException(400, "Decrypted config required in body")

    provider_id = body.get("provider_id", "deepseek")

    # Load provider base_url from providers.json
    import json as json_mod
    from app.config import settings
    with open(settings.providers_config, "r") as f:
        providers = json_mod.load(f)["providers"]
    provider = next((p for p in providers if p["id"] == provider_id), None)
    if not provider:
        # Check custom providers (would need decrypted blob)
        raise HTTPException(400, f"Provider {provider_id} not found in defaults. Use custom provider base_url.")

    base_url = provider["base_url"]

    # Load history
    msg_rows = await db.execute_fetchall(
        "SELECT role, speaker, content FROM messages WHERE room_id = ? ORDER BY created_at ASC",
        (room_id,),
    )
    # Note: content is encrypted client-side, but for relay the frontend sends decrypted history
    history = body.get("history", [])

    async def event_stream():
        queue = asyncio.Queue()

        async def on_token(data):
            await queue.put(("token", data))

        async def on_turn_done(data):
            await queue.put(("turn_done", data))

        async def on_error(data):
            await queue.put(("error", data))

        async def run_relay():
            new_msgs = await execute_relay(
                room_config, history, api_key, base_url, on_token, on_turn_done, on_error,
            )
            # Save new messages to DB (encrypted by frontend later)
            for msg in new_msgs:
                await db.execute(
                    "INSERT INTO messages (room_id, role, speaker, content, iv) VALUES (?, ?, ?, ?, ?)",
                    (room_id, msg["role"], msg["speaker"], msg["content"], ""),
                )
            await db.commit()
            await queue.put(("round_done", {}))

        task = asyncio.create_task(run_relay())

        while True:
            event_type, data = await queue.get()
            yield f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
            if event_type in ("round_done", "error"):
                break

    return StreamingResponse(event_stream(), media_type="text/event-stream")
```

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/relay_engine.py backend/tests/test_relay_engine.py backend/app/routers/relay.py
git commit -m "feat: relay engine with per-character context isolation and SSE streaming"
```

---

### Task 11: Admin Router

**Files:**
- Modify: `backend/app/routers/admin.py`

- [ ] **Step 1: Implement admin.py**

```python
# backend/app/routers/admin.py
from fastapi import APIRouter, Depends, HTTPException
from app.deps import require_admin_elevated
from app.models import InviteCreateRequest, RecoveryRequest
from app.database import get_db
from app.crypto import encrypt_admin_master, decrypt_admin_master, generate_recovery_key
from app.config import settings
import secrets
import aiosqlite

router = APIRouter()


@router.post("/invites")
async def create_invite(req: InviteCreateRequest, admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    code = secrets.token_urlsafe(16)
    await db.execute(
        "INSERT INTO invite_codes (code, expires_at) VALUES (?, datetime('now', '+{} days'))".format(req.expires_in_days),
        (code,),
    )
    await db.commit()
    return {"code": code}


@router.get("/invites")
async def list_invites(admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        """SELECT ic.*, u.username as used_by_name
           FROM invite_codes ic LEFT JOIN users u ON ic.used_by = u.id
           ORDER BY ic.created_at DESC"""
    )
    return [dict(r) for r in rows]


@router.get("/users")
async def list_users(admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        "SELECT id, username, role, totp_enabled, passkey_enabled, created_at FROM users ORDER BY created_at ASC"
    )
    return [dict(r) for r in rows]


@router.post("/users/{user_id}/recovery-key")
async def generate_user_recovery_key(user_id: int, admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    if not settings.admin_master_key:
        raise HTTPException(500, "Admin master key not configured")

    users = await db.execute_fetchall("SELECT id FROM users WHERE id = ?", (user_id,))
    if not users:
        raise HTTPException(404, "User not found")

    recovery_key = generate_recovery_key()
    encrypted_key = encrypt_admin_master(recovery_key, settings.admin_master_key)

    await db.execute("UPDATE users SET encrypted_recovery_key = ? WHERE id = ?", (encrypted_key, user_id))
    await db.commit()

    return {"recovery_key": recovery_key, "note": "Give this key to the user via a secure channel. It will be invalidated after use."}


@router.post("/users/{user_id}/reset-with-recovery")
async def reset_with_recovery(user_id: int, req: dict, db: aiosqlite.Connection = Depends(get_db)):
    """User provides recovery key + new encrypted blob to reset their password."""
    recovery_key = req.get("recovery_key")
    if not recovery_key:
        raise HTTPException(400, "recovery_key required")

    users = await db.execute_fetchall("SELECT encrypted_recovery_key FROM users WHERE id = ?", (user_id,))
    if not users or not users[0]["encrypted_recovery_key"]:
        raise HTTPException(404, "No recovery key set for this user")

    if not settings.admin_master_key:
        raise HTTPException(500, "Admin master key not configured")

    stored_encrypted = users[0]["encrypted_recovery_key"]
    try:
        stored_key = decrypt_admin_master(stored_encrypted, settings.admin_master_key)
    except Exception:
        raise HTTPException(500, "Failed to decrypt recovery key")

    if stored_key != recovery_key:
        raise HTTPException(403, "Invalid recovery key")

    # Reset: update encrypted blob, clear recovery key
    await db.execute(
        "UPDATE users SET encrypted_blob = ?, salt = ?, iv = ?, encrypted_recovery_key = NULL WHERE id = ?",
        (req.get("new_encrypted_blob", ""), req.get("salt", ""), req.get("iv", ""), user_id),
    )
    await db.commit()
    return {"ok": True, "note": "Password reset. Please set a new password via the frontend."}
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/routers/admin.py
git commit -m "feat: admin router (invite codes, user management, recovery key)"
```

---

### Task 12: Backend Dockerfile

**Files:**
- Create: `backend/Dockerfile`

- [ ] **Step 1: Create Dockerfile**

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Create data directory
RUN mkdir -p /app/data

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 2: Commit**

```bash
git add backend/Dockerfile
git commit -m "feat: backend Dockerfile"
```

---

## Phase 2: Frontend

### Task 13: Frontend Scaffolding

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/tsconfig.json`
- Create: `frontend/tailwind.config.js`
- Create: `frontend/index.html`
- Create: `frontend/src/main.ts`
- Create: `frontend/src/App.vue`

- [ ] **Step 1: Initialize Vue 3 project**

Run: `cd AI_Group_Roleplays && npm create vite@latest frontend -- --template vue-ts`
Then: `cd frontend && npm install`
Then: `npm install vue-router@4 pinia element-plus @element-plus/icons-vue tailwindcss @tailwindcss/vite`

- [ ] **Step 2: Configure vite.config.ts**

```typescript
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
  build: {
    outDir: 'dist',
  },
})
```

- [ ] **Step 3: Create src/main.ts**

```typescript
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import App from './App.vue'
import router from './router'
import './style.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(ElementPlus)
app.mount('#app')
```

- [ ] **Step 4: Create src/router/index.ts**

```typescript
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: () => import('../views/LoginView.vue') },
    { path: '/register', name: 'register', component: () => import('../views/RegisterView.vue') },
    { path: '/setup', name: 'setup', component: () => import('../views/SetupView.vue') },
    {
      path: '/',
      component: () => import('../components/AppLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        { path: '', name: 'dashboard', component: () => import('../views/DashboardView.vue') },
        { path: 'rooms', name: 'rooms', component: () => import('../views/RoomsView.vue') },
        { path: 'rooms/:id', name: 'chat', component: () => import('../views/ChatView.vue') },
        { path: 'rooms/:id/settings', name: 'room-settings', component: () => import('../views/RoomSettingsView.vue') },
        { path: 'library/characters', name: 'characters', component: () => import('../views/CharactersView.vue') },
        { path: 'library/worldbooks', name: 'worldbooks', component: () => import('../views/WorldBooksView.vue') },
        { path: 'providers', name: 'providers', component: () => import('../views/ProvidersView.vue') },
        { path: 'settings/account', name: 'account', component: () => import('../views/AccountView.vue') },
        { path: 'admin/invites', name: 'admin-invites', component: () => import('../views/AdminInvitesView.vue') },
        { path: 'admin/users', name: 'admin-users', component: () => import('../views/AdminUsersView.vue') },
      ],
    },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.meta.requiresAuth && !auth.token) {
    return { name: 'login' }
  }
})

export default router
```

- [ ] **Step 5: Commit**

```bash
git add frontend/
git commit -m "feat: Vue 3 + Vite + Element Plus + Tailwind frontend scaffolding"
```

---

### Task 14: Auth Store & Crypto Store

**Files:**
- Create: `frontend/src/stores/auth.ts`
- Create: `frontend/src/stores/crypto.ts`
- Create: `frontend/src/composables/useApi.ts`

- [ ] **Step 1: Implement auth.ts**

```typescript
// frontend/src/stores/auth.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(sessionStorage.getItem('jwt'))
  const role = ref<string | null>(sessionStorage.getItem('role'))

  function setAuth(t: string, r: string) {
    token.value = t
    role.value = r
    sessionStorage.setItem('jwt', t)
    sessionStorage.setItem('role', r)
  }

  function logout() {
    token.value = null
    role.value = null
    sessionStorage.removeItem('jwt')
    sessionStorage.removeItem('role')
    sessionStorage.removeItem('derived_key')
    localStorage.removeItem('encrypted_blob')
    localStorage.removeItem('salt')
    localStorage.removeItem('iv')
  }

  const isLoggedIn = computed(() => !!token.value)
  const isAdmin = computed(() => role.value === 'admin')

  return { token, role, setAuth, logout, isLoggedIn, isAdmin }
})
```

- [ ] **Step 2: Implement crypto.ts**

```typescript
// frontend/src/stores/crypto.ts
import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useCryptoStore = defineStore('crypto', () => {
  const derivedKey = ref<CryptoKey | null>(null)

  async function deriveKey(password: string, salt: string): Promise<CryptoKey> {
    const enc = new TextEncoder()
    const keyMaterial = await crypto.subtle.importKey('raw', enc.encode(password), 'PBKDF2', false, ['deriveKey'])
    const saltBytes = Uint8Array.from(atob(salt), c => c.charCodeAt(0))
    return crypto.subtle.deriveKey(
      { name: 'PBKDF2', salt: saltBytes, iterations: 100000, hash: 'SHA-256' },
      keyMaterial,
      { name: 'AES-GCM', length: 256 },
      false,
      ['encrypt', 'decrypt'],
    )
  }

  async function decrypt(encryptedBase64: string, iv: string, key: CryptoKey): Promise<string> {
    const enc = new TextEncoder()
    const ct = Uint8Array.from(atob(encryptedBase64), c => c.charCodeAt(0))
    const ivBytes = Uint8Array.from(atob(iv), c => c.charCodeAt(0))
    const plain = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: ivBytes }, key, ct)
    return new TextDecoder().decode(plain)
  }

  async function encrypt(plaintext: string, key: CryptoKey): Promise<{ encrypted: string; iv: string }> {
    const enc = new TextEncoder()
    const iv = crypto.getRandomValues(new Uint8Array(12))
    const ct = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, enc.encode(plaintext))
    return {
      encrypted: btoa(String.fromCharCode(...new Uint8Array(ct))),
      iv: btoa(String.fromCharCode(...iv)),
    }
  }

  async function unlock(password: string, salt: string, iv: string, encryptedBlob: string): Promise<any> {
    const key = await deriveKey(password, salt)
    derivedKey.value = key
    // Cache key in sessionStorage for refresh survival
    const rawKey = await crypto.subtle.exportKey('raw', key)
    sessionStorage.setItem('derived_key', btoa(String.fromCharCode(...new Uint8Array(rawKey))))
    localStorage.setItem('encrypted_blob', encryptedBlob)
    localStorage.setItem('salt', salt)
    localStorage.setItem('iv', iv)
    const decrypted = await decrypt(encryptedBlob, iv, key)
    return JSON.parse(decrypted)
  }

  async function tryRestore(): Promise<any | null> {
    const cachedKey = sessionStorage.getItem('derived_key')
    const blob = localStorage.getItem('encrypted_blob')
    const iv = localStorage.getItem('iv')
    if (!cachedKey || !blob || !iv) return null
    try {
      const rawKey = Uint8Array.from(atob(cachedKey), c => c.charCodeAt(0))
      const key = await crypto.subtle.importKey('raw', rawKey, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt'])
      derivedKey.value = key
      const decrypted = await decrypt(blob, iv, key)
      return JSON.parse(decrypted)
    } catch {
      return null
    }
  }

  async function encryptData(data: any): Promise<{ encrypted: string; iv: string }> {
    if (!derivedKey.value) throw new Error('Not unlocked')
    return encrypt(JSON.stringify(data), derivedKey.value)
  }

  return { derivedKey, deriveKey, decrypt, encrypt, unlock, tryRestore, encryptData }
})
```

- [ ] **Step 3: Implement useApi.ts**

```typescript
// frontend/src/composables/useApi.ts
import { useAuthStore } from '../stores/auth'

export function useApi() {
  const auth = useAuthStore()

  async function request(path: string, options: RequestInit = {}) {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(options.headers as Record<string, string> || {}),
    }
    if (auth.token) {
      headers['Authorization'] = `Bearer ${auth.token}`
    }
    const resp = await fetch(`/api${path}`, { ...options, headers })
    if (resp.status === 401) {
      auth.logout()
      window.location.href = '/login'
      throw new Error('Unauthorized')
    }
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({ detail: resp.statusText }))
      throw new Error(err.detail || 'Request failed')
    }
    return resp.json()
  }

  return { request }
}
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/stores/ frontend/src/composables/
git commit -m "feat: auth store, crypto store (PBKDF2+AES-GCM), and API composable"
```

---

### Task 15: Login & Register Views

**Files:**
- Create: `frontend/src/views/LoginView.vue`
- Create: `frontend/src/views/RegisterView.vue`
- Create: `frontend/src/views/SetupView.vue`

- [ ] **Step 1: Implement LoginView.vue**

```vue
<!-- frontend/src/views/LoginView.vue -->
<template>
  <div class="flex items-center justify-center min-h-screen bg-gradient-to-br from-slate-900 to-slate-700">
    <el-card class="w-96">
      <template #header>
        <h2 class="text-xl font-bold text-center">AI Group Roleplays</h2>
      </template>
      <el-form @submit.prevent="handleLogin">
        <el-form-item label="用户名">
          <el-input v-model="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="password" type="password" show-password />
        </el-form-item>
        <el-button type="primary" @click="handleLogin" :loading="loading" class="w-full">登录</el-button>
      </el-form>
      <div class="text-center mt-4">
        <router-link to="/register" class="text-blue-400 text-sm">没有账号？注册</router-link>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useCryptoStore } from '../stores/crypto'
import { useApi } from '../composables/useApi'
import { ElMessage } from 'element-plus'

const router = useRouter()
const auth = useAuthStore()
const crypto = useCryptoStore()
const { request } = useApi()
const username = ref('')
const password = ref('')
const loading = ref(false)

async function handleLogin() {
  loading.value = true
  try {
    const data = await request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username: username.value, password: password.value }),
    })
    auth.setAuth(data.token, data.role)
    await crypto.unlock(password.value, data.salt, data.iv, data.encrypted_blob)
    router.push('/')
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}
</script>
```

- [ ] **Step 2: Implement RegisterView.vue**

```vue
<!-- frontend/src/views/RegisterView.vue -->
<template>
  <div class="flex items-center justify-center min-h-screen bg-gradient-to-br from-slate-900 to-slate-700">
    <el-card class="w-96">
      <template #header>
        <h2 class="text-xl font-bold text-center">注册</h2>
      </template>
      <el-form @submit.prevent="handleRegister">
        <el-form-item label="邀请码">
          <el-input v-model="inviteCode" />
        </el-form-item>
        <el-form-item label="用户名">
          <el-input v-model="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="password" type="password" show-password />
        </el-form-item>
        <el-button type="primary" @click="handleRegister" :loading="loading" class="w-full">注册</el-button>
      </el-form>
      <div class="text-center mt-4">
        <router-link to="/login" class="text-blue-400 text-sm">已有账号？登录</router-link>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useCryptoStore } from '../stores/crypto'
import { useApi } from '../composables/useApi'
import { ElMessage } from 'element-plus'

const router = useRouter()
const auth = useAuthStore()
const crypto = useCryptoStore()
const { request } = useApi()
const inviteCode = ref('')
const username = ref('')
const password = ref('')
const loading = ref(false)

async function handleRegister() {
  loading.value = true
  try {
    // Generate salt and derive key
    const saltArray = window.crypto.getRandomValues(new Uint8Array(16))
    const salt = btoa(String.fromCharCode(...saltArray))

    // Encrypt empty initial blob
    const key = await crypto.deriveKey(password.value, salt)
    const { encrypted, iv } = await crypto.encrypt(JSON.stringify({ api_keys: {}, custom_providers: [], characters: [], world_books: [] }), key)

    const data = await request('/auth/register', {
      method: 'POST',
      body: JSON.stringify({
        username: username.value,
        password: password.value,
        invite_code: inviteCode.value,
        encrypted_blob: encrypted,
        salt,
        iv,
      }),
    })
    auth.setAuth(data.token, 'user')
    // Unlock with the key we just derived
    await crypto.unlock(password.value, salt, iv, encrypted)
    router.push('/')
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}
</script>
```

- [ ] **Step 3: Implement SetupView.vue**

```vue
<!-- frontend/src/views/SetupView.vue -->
<template>
  <div class="flex items-center justify-center min-h-screen bg-gradient-to-br from-slate-900 to-slate-700">
    <el-card class="w-96">
      <template #header>
        <h2 class="text-xl font-bold text-center">首次管理员设置</h2>
      </template>
      <el-form v-if="!setupComplete" @submit.prevent="handleSetup">
        <el-form-item label="用户名">
          <el-input v-model="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="password" type="password" show-password />
        </el-form-item>
        <el-button type="primary" @click="handleSetup" :loading="loading" class="w-full">创建管理员</el-button>
      </el-form>
      <div v-else class="text-center">
        <p class="text-green-500 mb-4">管理员创建成功！请绑定 TOTP 和 Passkey。</p>
        <router-link to="/">
          <el-button type="primary">进入控制台</el-button>
        </router-link>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useCryptoStore } from '../stores/crypto'
import { useApi } from '../composables/useApi'
import { ElMessage } from 'element-plus'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const cryptoStore = useCryptoStore()
const { request } = useApi()
const username = ref('')
const password = ref('')
const loading = ref(false)
const setupComplete = ref(false)

onMounted(async () => {
  const status = await request('/setup/status')
  if (status.setup_complete) {
    router.push('/login')
  }
})

async function handleSetup() {
  loading.value = true
  try {
    const token = route.query.token as string
    if (!token) {
      ElMessage.error('缺少设置 token')
      return
    }
    const saltArray = window.crypto.getRandomValues(new Uint8Array(16))
    const salt = btoa(String.fromCharCode(...saltArray))
    const key = await cryptoStore.deriveKey(password.value, salt)
    const { encrypted, iv } = await cryptoStore.encrypt(JSON.stringify({ api_keys: {}, custom_providers: [], characters: [], world_books: [] }), key)

    const data = await request('/setup/init', {
      method: 'POST',
      body: JSON.stringify({ token, username: username.value, password: password.value, encrypted_blob: encrypted, salt, iv }),
    })
    auth.setAuth(data.token, 'admin')
    await cryptoStore.unlock(password.value, salt, iv, encrypted)
    setupComplete.value = true
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}
</script>
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/views/LoginView.vue frontend/src/views/RegisterView.vue frontend/src/views/SetupView.vue
git commit -m "feat: login, register, and first-admin setup views"
```

---

### Task 16: App Layout & Dashboard

**Files:**
- Create: `frontend/src/components/AppLayout.vue`
- Create: `frontend/src/views/DashboardView.vue`

- [ ] **Step 1: Implement AppLayout.vue**

```vue
<!-- frontend/src/components/AppLayout.vue -->
<template>
  <el-container class="h-screen">
    <el-aside width="220px" class="bg-slate-800 text-white">
      <div class="p-4 text-lg font-bold border-b border-slate-700">AI Group RP</div>
      <el-menu :default-active="$route.path" router background-color="#1e293b" text-color="#e2e8f0" active-text-color="#3b82f6">
        <el-menu-item index="/">
          <span>仪表盘</span>
        </el-menu-item>
        <el-menu-item index="/rooms">
          <span>房间管理</span>
        </el-menu-item>
        <el-sub-menu index="library">
          <template #title>角色库</template>
          <el-menu-item index="/library/characters">角色卡</el-menu-item>
          <el-menu-item index="/library/worldbooks">世界书</el-menu-item>
        </el-sub-menu>
        <el-menu-item index="/providers">
          <span>提供商</span>
        </el-menu-item>
        <el-sub-menu v-if="auth.isAdmin" index="admin">
          <template #title>系统管理</template>
          <el-menu-item index="/admin/invites">邀请码</el-menu-item>
          <el-menu-item index="/admin/users">账号</el-menu-item>
        </el-sub-menu>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="flex items-center justify-between border-b bg-white">
        <span class="text-lg">{{ $route.meta.title || '' }}</span>
        <el-dropdown @command="handleCommand">
          <span class="cursor-pointer">{{ auth.role === 'admin' ? '管理员' : '用户' }} ▼</span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="account">个人设置</el-dropdown-item>
              <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <el-main class="bg-gray-50">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()

function handleCommand(cmd: string) {
  if (cmd === 'logout') {
    auth.logout()
    router.push('/login')
  } else if (cmd === 'account') {
    router.push('/settings/account')
  }
}
</script>
```

- [ ] **Step 2: Implement DashboardView.vue (placeholder)**

```vue
<!-- frontend/src/views/DashboardView.vue -->
<template>
  <div>
    <el-row :gutter="20">
      <el-col :span="8">
        <el-card>
          <template #header>房间数</template>
          <div class="text-3xl font-bold">{{ roomCount }}</div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useApi } from '../composables/useApi'

const { request } = useApi()
const roomCount = ref(0)

onMounted(async () => {
  try {
    const rooms = await request('/rooms')
    roomCount.value = rooms.length
  } catch {}
})
</script>
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/AppLayout.vue frontend/src/views/DashboardView.vue
git commit -m "feat: app layout with sidebar nav and dashboard"
```

---

### Task 17: Rooms & Chat Views

**Files:**
- Create: `frontend/src/views/RoomsView.vue`
- Create: `frontend/src/views/ChatView.vue`
- Create: `frontend/src/components/ChatBubble.vue`

- [ ] **Step 1: Implement RoomsView.vue**

```vue
<!-- frontend/src/views/RoomsView.vue -->
<template>
  <div>
    <div class="mb-4 flex justify-between items-center">
      <h2 class="text-xl font-bold">房间管理</h2>
      <el-button type="primary" @click="showCreate = true">新建房间</el-button>
    </div>
    <el-table :data="rooms" stripe>
      <el-table-column prop="name" label="房间名" />
      <el-table-column prop="created_at" label="创建时间" width="200" />
      <el-table-column label="操作" width="200">
        <template #default="{ row }">
          <el-button size="small" @click="$router.push(`/rooms/${row.id}`)">进入</el-button>
          <el-button size="small" @click="$router.push(`/rooms/${row.id}/settings`)">设置</el-button>
          <el-button size="small" type="danger" @click="deleteRoom(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="showCreate" title="新建房间">
      <el-form>
        <el-form-item label="房间名">
          <el-input v-model="newRoomName" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreate = false">取消</el-button>
        <el-button type="primary" @click="createRoom">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { useCryptoStore } from '../stores/crypto'
import { ElMessage } from 'element-plus'

const { request } = useApi()
const crypto = useCryptoStore()
const rooms = ref<any[]>([])
const showCreate = ref(false)
const newRoomName = ref('')

onMounted(async () => {
  rooms.value = await request('/rooms')
})

async function createRoom() {
  const defaultConfig = {
    system_prompt: '你是一个角色扮演AI，用第一人称说话，禁止OOC。',
    characters: [],
    relay_order: [],
    history_depth: 4,
    auto_relay: true,
  }
  const { encrypted, iv } = await crypto.encryptData(defaultConfig)
  await request('/rooms', {
    method: 'POST',
    body: JSON.stringify({ name: newRoomName.value, encrypted_config: encrypted, config_iv: iv }),
  })
  rooms.value = await request('/rooms')
  showCreate.value = false
  newRoomName.value = ''
}

async function deleteRoom(id: number) {
  await request(`/rooms/${id}`, { method: 'DELETE' })
  rooms.value = await request('/rooms')
}
</script>
```

- [ ] **Step 2: Implement ChatBubble.vue**

```vue
<!-- frontend/src/components/ChatBubble.vue -->
<template>
  <div :class="['flex mb-3', isUser ? 'justify-end' : 'justify-start']">
    <div :class="['max-w-2xl', isUser ? 'text-right' : '']">
      <div class="text-xs text-gray-500 mb-1">{{ speaker }}</div>
      <div :class="['inline-block px-4 py-2 rounded-lg', bubbleClass]">
        {{ content }}
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ speaker: string; content: string; role: string }>()
const isUser = props.role === 'user'
const bubbleClass = isUser ? 'bg-blue-500 text-white' : 'bg-white border'
</script>
```

- [ ] **Step 3: Implement ChatView.vue**

```vue
<!-- frontend/src/views/ChatView.vue -->
<template>
  <div class="flex flex-col h-full">
    <div class="flex-1 overflow-y-auto p-4">
      <ChatBubble v-for="msg in messages" :key="msg.id" :speaker="msg.speaker" :content="msg.content" :role="msg.role" />
      <div v-if="relayStatus" class="text-sm text-gray-500 mt-2">{{ relayStatus }}</div>
    </div>
    <div class="border-t p-4 flex gap-2">
      <el-input v-model="inputText" placeholder="输入消息..." @keyup.enter="sendMessage" />
      <el-button type="primary" @click="sendMessage" :loading="relaying">发送</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useApi } from '../composables/useApi'
import { useCryptoStore } from '../stores/crypto'
import { useAuthStore } from '../stores/auth'
import ChatBubble from '../components/ChatBubble.vue'

const route = useRoute()
const { request } = useApi()
const crypto = useCryptoStore()
const auth = useAuthStore()
const roomId = route.params.id as string
const messages = ref<any[]>([])
const inputText = ref('')
const relaying = ref(false)
const relayStatus = ref('')

let roomConfig: any = null

onMounted(async () => {
  // Load room and decrypt config
  const room = await request(`/rooms/${roomId}`)
  roomConfig = JSON.parse(await crypto.decrypt(room.encrypted_config, room.config_iv, crypto.derivedKey!))

  // Load and decrypt messages
  const msgs = await request(`/rooms/${roomId}/messages`)
  messages.value = await Promise.all(msgs.map(async (m: any) => ({
    ...m,
    content: m.iv ? await crypto.decrypt(m.content, m.iv, crypto.derivedKey!) : m.content,
  })))
})

async function sendMessage() {
  if (!inputText.value.trim()) return

  // Encrypt message
  const { encrypted, iv } = await crypto.encryptData(inputText.value)

  // Save user message
  await request(`/rooms/${roomId}/messages`, {
    method: 'POST',
    body: JSON.stringify({ content: encrypted, iv, speaker: '用户' }),
  })

  messages.value.push({ role: 'user', speaker: '用户', content: inputText.value })
  const userInput = inputText.value
  inputText.value = ''

  // Trigger relay
  relaying.value = true
  relayStatus.value = '接力中...'

  // Build history for relay (plaintext)
  const history = messages.value.map(m => ({ role: m.role, speaker: m.speaker, content: m.content }))

  const resp = await fetch(`/api/rooms/${roomId}/relay`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${auth.token}`,
      'X-Api-Key': roomConfig.characters[0]?.api_key || '',
    },
    body: JSON.stringify({ config: roomConfig, history }),
  })

  const reader = resp.body?.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let currentEvent = ''

  while (reader) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    const lines = buffer.split('\n')
    buffer = lines.pop() || ''

    for (const line of lines) {
      if (line.startsWith('event: ')) {
        currentEvent = line.slice(7).trim()
      } else if (line.startsWith('data: ')) {
        try {
          const data = JSON.parse(line.slice(6))
          if (currentEvent === 'token') {
            const last = messages.value[messages.value.length - 1]
            if (last?.speaker === data.speaker && last?.role === 'assistant') {
              last.content += data.delta
            } else {
              messages.value.push({ role: 'assistant', speaker: data.speaker, content: data.delta })
            }
          } else if (currentEvent === 'turn_done') {
            relayStatus.value = `${data.speaker} 完成`
          } else if (currentEvent === 'round_done') {
            relayStatus.value = ''
          } else if (currentEvent === 'error') {
            relayStatus.value = `${data.speaker} 出错: ${data.error}`
          }
        } catch {}
      }
    }
  }

  relaying.value = false
}
</script>
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/views/RoomsView.vue frontend/src/views/ChatView.vue frontend/src/components/ChatBubble.vue
git commit -m "feat: rooms list and chat view with SSE relay"
```

---

### Task 18: Remaining Views (Stubs)

**Files:**
- Create: `frontend/src/views/CharactersView.vue`
- Create: `frontend/src/views/WorldBooksView.vue`
- Create: `frontend/src/views/ProvidersView.vue`
- Create: `frontend/src/views/AccountView.vue`
- Create: `frontend/src/views/AdminInvitesView.vue`
- Create: `frontend/src/views/AdminUsersView.vue`
- Create: `frontend/src/views/RoomSettingsView.vue`

These views need full implementations, but for the MVP they can be stubs that show the page title and a "coming soon" message. The relay engine and auth are the critical path.

- [ ] **Step 1: Create stub views**

For each view file, create a minimal template:

```vue
<template>
  <div>
    <h2 class="text-xl font-bold mb-4">Page Title</h2>
    <el-empty description="功能开发中" />
  </div>
</template>
```

Replace "Page Title" with the appropriate name for each view.

- [ ] **Step 2: Commit**

```bash
git add frontend/src/views/
git commit -m "feat: stub views for characters, world books, providers, account, admin"
```

---

## Phase 3: Deployment

### Task 19: Docker Compose & Nginx

**Files:**
- Create: `docker-compose.yml`
- Create: `nginx/chat.example.com.conf`

- [ ] **Step 1: Create docker-compose.yml**

```yaml
version: '3.8'
services:
  ai-group-chat:
    build: ./backend
    container_name: ai-group-chat
    restart: unless-stopped
    ports:
      - "127.0.0.1:8000:8000"
    volumes:
      - ./data:/app/data
    environment:
      - SECRET_KEY=${SECRET_KEY:-change-me}
      - ADMIN_MASTER_KEY=${ADMIN_MASTER_KEY:-change-me}
```

- [ ] **Step 2: Create Nginx config**

```nginx
server {
    listen 443 ssl;
    server_name chat.example.com;

    # EdgeOne handles SSL, this receives proxied requests
    ssl_certificate /etc/nginx/ssl/chat.example.com.pem;
    ssl_certificate_key /etc/nginx/ssl/chat.example.com.key;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # SSE support
        proxy_buffering off;
        proxy_cache off;
        proxy_set_header Connection '';
        proxy_http_version 1.1;
        chunked_transfer_encoding off;
    }
}
```

- [ ] **Step 3: Commit**

```bash
git add docker-compose.yml nginx/
git commit -m "feat: Docker Compose and Nginx config for deployment"
```

---

### Task 20: Build & Deploy Script

- [ ] **Step 1: Build frontend**

Run:
```bash
cd frontend && npm run build
```

Expected: `dist/` folder created in `frontend/`

- [ ] **Step 2: Build and start Docker container**

Run:
```bash
cd AI_Group_Roleplays
docker compose build
docker compose up -d
```

- [ ] **Step 3: Verify first admin setup**

1. Check container logs: `docker logs ai-group-chat` — look for the setup token
2. Visit `http://xxx.xxx.xxx.xxx:8000/setup?token=<token>`
3. Create admin account
4. Verify redirect to dashboard

- [ ] **Step 4: Configure domain (after admin setup)**

1. DNSPod: Add CNAME record `chat.example.com`
2. EdgeOne: Add acceleration domain
3. Upload Nginx config to server
4. Restart Nginx

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "chore: build and deploy to server"
```

---

## Summary

| Phase | Tasks | Description |
|-------|-------|-------------|
| Phase 1 | Task 1-12 | Backend: scaffolding, crypto, auth, rooms, relay engine, admin, Dockerfile |
| Phase 2 | Task 13-18 | Frontend: scaffolding, auth/crypto stores, login/register, layout, chat, stubs |
| Phase 3 | Task 19-20 | Deployment: Docker Compose, Nginx, first admin setup, domain config |

**Critical path:** Task 1 → 2 → 3 → 4 → 6 → 8 → 10 → 13 → 14 → 15 → 17 → 19 → 20

**MVP scope:** Tasks 1-12 (backend) + Tasks 13-17 (frontend core) + Tasks 19-20 (deploy). Stubs in Task 18 can be filled in later.
