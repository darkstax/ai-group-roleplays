# SSH 密钥调试接口 + 全用户 Passkey-Only 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为管理员提供 SSH 密钥认证的完整调试后门（REST + WebSocket 终端 + 明文数据），同时将 passkey-only 登录开放给所有用户。

**Architecture:** SSH 认证使用 challenge-response（服务端存公钥，客户端私钥签名）。调试功能通过独立的 `/api/debug` 路由提供 REST + WebSocket。Passkey-only 仅移除 admin 限制。

**Tech Stack:** Python cryptography (SSH key parsing + signature verify), FastAPI WebSocket, 现有 JWT + deps 体系

---

## 文件结构

### 新建文件
| 文件 | 职责 |
|------|------|
| `backend/app/routers/ssh_auth.py` | SSH 认证端点（register/keys/delete/challenge/verify） |
| `backend/app/routers/debug.py` | 调试端点（REST 明文数据 + WebSocket 终端） |
| `backend/app/ssh_verify.py` | SSH 公钥解析和签名验证工具函数 |
| `backend/tests/test_ssh_auth.py` | SSH 认证测试 |
| `backend/tests/test_debug.py` | 调试端点测试 |

### 修改文件
| 文件 | 变更 |
|------|------|
| `backend/app/schema.sql` | users 表增加 `ssh_public_keys` 列 |
| `backend/app/database.py` | `_migrate_columns()` 增加 SSH 列迁移 |
| `backend/app/models.py` | 新增 SSH 相关 Pydantic 模型 |
| `backend/app/main.py` | 挂载 ssh_auth 和 debug 路由 |
| `backend/app/routers/passkey.py` | 移除 passkey-only 的 admin 检查 |
| `frontend/src/views/AccountView.vue` | 移除 isAdmin 限制 + 新增 SSH 密钥管理区 |
| `frontend/src/views/LoginView.vue` | 无变更（passkey 登录已支持 usernameless） |

---

## 任务 1: Passkey-Only 开放（后端）

**预计时间：5 分钟。无依赖，可立即开始。**

**Files:**
- Modify: `backend/app/routers/passkey.py:335` 和 `passkey.py:361`

- [ ] **Step 1: 移除 enable 端点的 admin 检查**

在 `passkey.py` 中找到 `enable_passkey_only` 函数（约第 328 行），删除这两行：
```python
    if user["role"] != "admin":
        raise HTTPException(403, "Passkey-only login is restricted to admin users")
```
同时更新 docstring：`"""Enable passkey-only login."""`（去掉 "admin only"）

- [ ] **Step 2: 移除 disable 端点的 admin 检查**

在 `passkey.py` 中找到 `disable_passkey_only` 函数（约第 355 行），删除这两行：
```python
    if user["role"] != "admin":
        raise HTTPException(403, "Passkey-only login is restricted to admin users")
```
同时更新 docstring：`"""Disable passkey-only login."""`

- [ ] **Step 3: 测试**

```bash
cd backend && python -m pytest tests/ -v -k "passkey" 2>&1 | tail -20
```

- [ ] **Step 4: Commit**

```bash
git add backend/app/routers/passkey.py
git commit -m "feat: remove admin-only restriction from passkey-only login"
```

---

## 任务 2: Passkey-Only 开放（前端）

**预计时间：5 分钟。无依赖，可立即开始。**

**Files:**
- Modify: `frontend/src/views/AccountView.vue:116`

- [ ] **Step 1: 移除 isAdmin 条件**

在 `AccountView.vue` 模板中找到 passkey-only toggle 区域（约第 116 行），将：
```html
    <template v-if="isAdmin">
```
改为：
```html
    <template>
```

- [ ] **Step 2: TypeScript 检查 + 构建**

```bash
cd frontend && npm run build
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/views/AccountView.vue
git commit -m "feat: show passkey-only toggle for all users, not just admins"
```

---

## 任务 3: SSH 公钥解析工具模块

**预计时间：10 分钟。无依赖，可立即开始。**

**Files:**
- Create: `backend/app/ssh_verify.py`
- Test: `backend/tests/test_ssh_auth.py`

- [ ] **Step 1: 写测试**

创建 `backend/tests/test_ssh_auth.py`：

```python
"""Tests for SSH key parsing and signature verification."""
import pytest
import base64
import hashlib
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15

from app.ssh_verify import parse_ssh_public_key, compute_fingerprint, verify_ssh_signature


class TestParseSSHPublicKey:
    def test_parse_ed25519(self):
        """Can parse an Ed25519 SSH public key."""
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        ssh_bytes = public_key.public_bytes(
            serialization.Encoding.OpenSSH,
            serialization.PublicFormat.OpenSSH,
        )
        key_content = ssh_bytes.decode()
        parsed = parse_ssh_public_key(key_content)
        assert parsed is not None
        assert parsed.key_size == 256

    def test_parse_rsa_2048(self):
        """Can parse an RSA-2048 SSH public key."""
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public_key = private_key.public_key()
        ssh_bytes = public_key.public_bytes(
            serialization.Encoding.OpenSSH,
            serialization.PublicFormat.OpenSSH,
        )
        key_content = ssh_bytes.decode()
        parsed = parse_ssh_public_key(key_content)
        assert parsed is not None
        assert parsed.key_size == 2048

    def test_parse_invalid_returns_none(self):
        """Returns None for invalid key content."""
        assert parse_ssh_public_key("not-a-valid-key") is None
        assert parse_ssh_public_key("") is None


class TestFingerprint:
    def test_fingerprint_format(self):
        """Fingerprint should be SHA256:base64 format."""
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        ssh_bytes = public_key.public_bytes(
            serialization.Encoding.OpenSSH,
            serialization.PublicFormat.OpenSSH,
        )
        fp = compute_fingerprint(ssh_bytes.decode())
        assert fp.startswith("SHA256:")
        assert len(fp) > 10


class TestVerifySignature:
    def test_ed25519_valid_signature(self):
        """Valid Ed25519 signature passes verification."""
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        ssh_bytes = public_key.public_bytes(
            serialization.Encoding.OpenSSH,
            serialization.PublicFormat.OpenSSH,
        )

        challenge = b"test challenge nonce 32 bytes!!!!"
        signature = private_key.sign(challenge)

        assert verify_ssh_signature(ssh_bytes.decode(), challenge, signature) is True

    def test_ed25519_invalid_signature(self):
        """Invalid Ed25519 signature fails verification."""
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        ssh_bytes = public_key.public_bytes(
            serialization.Encoding.OpenSSH,
            serialization.PublicFormat.OpenSSH,
        )

        challenge = b"test challenge nonce 32 bytes!!!!"
        bad_signature = b"\x00" * 64

        assert verify_ssh_signature(ssh_bytes.decode(), challenge, bad_signature) is False

    def test_rsa_signature(self):
        """Valid RSA-SHA256 signature passes verification."""
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public_key = private_key.public_key()
        ssh_bytes = public_key.public_bytes(
            serialization.Encoding.OpenSSH,
            serialization.PublicFormat.OpenSSH,
        )

        challenge = b"test challenge nonce 32 bytes!!!!"
        signature = private_key.sign(challenge, PKCS1v15(), hashes.SHA256())

        assert verify_ssh_signature(ssh_bytes.decode(), challenge, signature) is True

    def test_none_key_returns_false(self):
        """None key_content returns False."""
        assert verify_ssh_signature("", b"challenge", b"sig") is False
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd backend && python -m pytest tests/test_ssh_auth.py -v
```
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ssh_verify'`

- [ ] **Step 3: 实现 ssh_verify.py**

创建 `backend/app/ssh_verify.py`：

```python
"""SSH public key parsing and signature verification utilities.

Uses the `cryptography` library to parse SSH public keys (Ed25519, RSA)
and verify challenge-response signatures.
"""
import base64
import hashlib
import logging
from typing import Optional

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.serialization import load_ssh_public_key

logger = logging.getLogger("uvicorn.error")


def parse_ssh_public_key(key_content: str) -> Optional[object]:
    """Parse an SSH public key string and return a public key object.

    Supports: ssh-ed25519, ssh-rsa
    Returns None if parsing fails.
    """
    if not key_content or not key_content.strip():
        return None
    try:
        key_content = key_content.strip()
        # Validate it looks like an SSH public key
        if not key_content.startswith(("ssh-ed25519", "ssh-rsa")):
            return None
        public_key = load_ssh_public_key(key_content.encode())
        return public_key
    except Exception as e:
        logger.warning("Failed to parse SSH public key: %s", e)
        return None


def compute_fingerprint(key_content: str) -> str:
    """Compute SHA256 fingerprint of an SSH public key string.

    Returns format: "SHA256:<base64>"
    """
    key_content = key_content.strip()
    # The raw key bytes (without comment) for fingerprinting
    parts = key_content.split()
    if len(parts) < 2:
        return ""
    raw = base64.b64decode(parts[1])
    digest = hashlib.sha256(raw).digest()
    b64 = base64.b64encode(digest).rstrip(b"=").decode()
    return f"SHA256:{b64}"


def verify_ssh_signature(key_content: str, challenge: bytes, signature: bytes) -> bool:
    """Verify a signature against an SSH public key.

    Args:
        key_content: SSH public key string (e.g. "ssh-ed25519 AAAA...")
        challenge: The original challenge bytes that were signed
        signature: The raw signature bytes (not base64)

    Returns True if signature is valid, False otherwise.
    """
    public_key = parse_ssh_public_key(key_content)
    if public_key is None:
        return False

    try:
        if isinstance(public_key, Ed25519PublicKey):
            public_key.verify(signature, challenge)
            return True
        elif isinstance(public_key, RSAPublicKey):
            public_key.verify(signature, challenge, PKCS1v15(), hashes.SHA256())
            return True
        else:
            logger.warning("Unsupported SSH key type: %s", type(public_key).__name__)
            return False
    except Exception:
        return False
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd backend && python -m pytest tests/test_ssh_auth.py -v
```
Expected: 全部 PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/ssh_verify.py backend/tests/test_ssh_auth.py
git commit -m "feat: add SSH public key parsing and signature verification module"
```

---

## 任务 4: SSH 认证 API 端点

**预计时间：15 分钟。依赖任务 3。**

**Files:**
- Modify: `backend/app/schema.sql` — 增加 `ssh_public_keys` 列定义
- Modify: `backend/app/database.py` — `_migrate_columns()` 增加迁移
- Modify: `backend/app/models.py` — 新增 SSH 请求模型
- Create: `backend/app/routers/ssh_auth.py` — SSH 认证路由
- Modify: `backend/app/main.py` — 挂载新路由

- [ ] **Step 1: 更新 schema.sql**

在 `backend/app/schema.sql` 的 users 表定义中，`created_at` 之前添加新列：
```sql
    ssh_public_keys TEXT DEFAULT '[]',
```

- [ ] **Step 2: 添加数据库迁移**

在 `backend/app/database.py` 的 `_migrate_columns()` 函数中，添加迁移调用（在函数末尾的其他迁移之后）：

```python
    # SSH public keys column
    await _add_column_if_missing(db, "users", "ssh_public_keys", "TEXT DEFAULT '[]'")
```

- [ ] **Step 3: 添加 Pydantic 模型**

在 `backend/app/models.py` 的 `RecoveryResetRequest` 之后（约第 120 行），添加：

```python
# SSH Auth
class SSHRegisterRequest(BaseModel):
    key_content: str  # Full SSH public key string, e.g. "ssh-ed25519 AAAA..."

class SSHChallengeRequest(BaseModel):
    fingerprint: str

class SSHVerifyRequest(BaseModel):
    fingerprint: str
    signature: str  # base64-encoded signature
```

- [ ] **Step 4: 创建 ssh_auth.py 路由**

创建 `backend/app/routers/ssh_auth.py`：

```python
"""SSH key authentication endpoints for admin debug access.

Flow:
1. Admin registers SSH public key (via normal JWT auth)
2. Client requests challenge for a fingerprint
3. Client signs challenge with private key, sends signature back
4. Server verifies and issues elevated admin JWT
"""
import base64
import json
import secrets
import logging
from fastapi import APIRouter, Depends, HTTPException
from app.deps import get_current_user
from app.database import get_db
from app.models import SSHRegisterRequest, SSHChallengeRequest, SSHVerifyRequest
from app.ssh_verify import parse_ssh_public_key, compute_fingerprint, verify_ssh_signature
from app.crypto import create_jwt
import aiosqlite

logger = logging.getLogger("uvicorn.error")

router = APIRouter()

# In-memory challenge store: fingerprint -> { challenge, user_id }
_ssh_challenges: dict[str, dict] = {}


@router.post("/ssh/register")
async def register_ssh_key(
    req: SSHRegisterRequest,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Register an SSH public key for the authenticated user."""
    if user["role"] != "admin":
        raise HTTPException(403, "SSH key auth is admin-only")

    public_key = parse_ssh_public_key(req.key_content)
    if public_key is None:
        raise HTTPException(400, "Invalid SSH public key. Supported: ssh-ed25519, ssh-rsa")

    fingerprint = compute_fingerprint(req.key_content)
    if not fingerprint:
        raise HTTPException(400, "Could not compute fingerprint")

    keys = json.loads(user.get("ssh_public_keys") or "[]")

    # Check for duplicate fingerprint
    for k in keys:
        if k["fingerprint"] == fingerprint:
            raise HTTPException(409, "Key already registered")

    keys.append({
        "key_content": req.key_content.strip(),
        "fingerprint": fingerprint,
    })

    await db.execute(
        "UPDATE users SET ssh_public_keys = ? WHERE id = ?",
        (json.dumps(keys), user["id"]),
    )
    await db.commit()

    return {"ok": True, "fingerprint": fingerprint}


@router.get("/ssh/keys")
async def list_ssh_keys(
    user: dict = Depends(get_current_user),
):
    """List registered SSH public keys (without key content)."""
    keys = json.loads(user.get("ssh_public_keys") or "[]")
    return [{"fingerprint": k["fingerprint"], "key_type": k["key_content"].split()[0]} for k in keys]


@router.delete("/ssh/keys/{fingerprint}")
async def delete_ssh_key(
    fingerprint: str,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Delete an SSH public key by fingerprint."""
    keys = json.loads(user.get("ssh_public_keys") or "[]")
    new_keys = [k for k in keys if k["fingerprint"] != fingerprint]
    if len(new_keys) == len(keys):
        raise HTTPException(404, "Key not found")

    await db.execute(
        "UPDATE users SET ssh_public_keys = ? WHERE id = ?",
        (json.dumps(new_keys), user["id"]),
    )
    await db.commit()
    return {"ok": True}


@router.post("/ssh/challenge")
async def ssh_challenge(
    req: SSHChallengeRequest,
    db: aiosqlite.Connection = Depends(get_db),
):
    """Request a challenge for SSH key authentication.

    Client must provide the fingerprint of the key they want to authenticate with.
    Returns a random nonce to be signed by the private key.
    """
    # Find user with this fingerprint
    all_users = await db.execute_fetchall(
        "SELECT id, ssh_public_keys FROM users WHERE ssh_public_keys IS NOT NULL AND ssh_public_keys != '[]'"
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

    # Generate 32-byte random challenge
    nonce = secrets.token_bytes(32)
    _ssh_challenges[req.fingerprint] = {
        "challenge": nonce,
        "user_id": target_user["id"],
    }

    return {
        "challenge": base64.b64encode(nonce).decode(),
    }


@router.post("/ssh/verify")
async def ssh_verify(
    req: SSHVerifyRequest,
    db: aiosqlite.Connection = Depends(get_db),
):
    """Verify SSH signature and issue elevated admin JWT."""
    pending = _ssh_challenges.pop(req.fingerprint, None)
    if not pending:
        raise HTTPException(400, "No pending challenge for this fingerprint")

    user_rows = await db.execute_fetchall(
        "SELECT * FROM users WHERE id = ?", (pending["user_id"],)
    )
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
        sig_bytes = base64.b64decode(req.signature)
    except Exception:
        raise HTTPException(400, "Invalid base64 signature")

    if not verify_ssh_signature(key_content, pending["challenge"], sig_bytes):
        raise HTTPException(401, "Signature verification failed")

    # Issue elevated admin JWT
    token = create_jwt({
        "sub": str(user["id"]),
        "role": user["role"],
        "auth_level": "elevated",
        "auth_method": "ssh_key",
        "auth_methods": ["ssh_key"],
    })

    return {
        "token": token,
        "user_id": user["id"],
        "role": user["role"],
        "auth_level": "elevated",
    }
```

- [ ] **Step 5: 挂载路由到 main.py**

在 `backend/app/main.py` 的 import 行（第 11 行），添加 `ssh_auth` 和 `debug`：
```python
from app.routers import auth, users, providers, rooms, relay, admin, setup, characters, worldbooks, passkey, ssh_auth
```

在路由挂载区域（约第 49 行之后），添加：
```python
app.include_router(ssh_auth.router,  prefix="/api/auth",        tags=["ssh_auth"])
```

- [ ] **Step 6: 运行测试**

```bash
cd backend && python -m pytest tests/test_ssh_auth.py -v
```

- [ ] **Step 7: Commit**

```bash
git add backend/app/schema.sql backend/app/database.py backend/app/models.py backend/app/routers/ssh_auth.py backend/app/main.py
git commit -m "feat: add SSH key authentication API endpoints"
```

---

## 任务 5: 调试 API 端点（REST + WebSocket）

**预计时间：20 分钟。依赖任务 4（需要 SSH 认证的 elevated JWT）。**

**Files:**
- Create: `backend/app/routers/debug.py`
- Modify: `backend/app/main.py` — 挂载 debug 路由

- [ ] **Step 1: 创建 debug.py 路由**

创建 `backend/app/routers/debug.py`：

```python
"""Debug API endpoints for admin troubleshooting.

Provides:
- REST endpoints for plaintext data access (characters, worldbooks, rooms, messages)
- WebSocket terminal for interactive Python/SQL execution

All endpoints require elevated admin JWT.
"""
import json
import ast
import io
import sys
import time
import asyncio
import logging
import traceback
from contextlib import redirect_stdout, redirect_stderr
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from app.deps import require_admin_elevated
from app.database import get_db
from app.crypto import decrypt
import aiosqlite

logger = logging.getLogger("uvicorn.error")

router = APIRouter()

# --- REST: Plaintext data access ---

@router.get("/data/characters")
async def debug_characters(
    admin: dict = Depends(require_admin_elevated),
    db: aiosqlite.Connection = Depends(get_db),
):
    """List all characters with plaintext card_text."""
    rows = await db.execute_fetchall(
        "SELECT id, user_id, name, card_text, model, temperature, avatar_url, created_at FROM characters"
    )
    return [dict(r) for r in rows]


@router.get("/data/worldbooks")
async def debug_worldbooks(
    admin: dict = Depends(require_admin_elevated),
    db: aiosqlite.Connection = Depends(get_db),
):
    """List all world books with plaintext entries_json."""
    rows = await db.execute_fetchall(
        "SELECT id, user_id, name, description, entries_json FROM world_books"
    )
    return [dict(r) for r in rows]


@router.get("/data/rooms")
async def debug_rooms(
    admin: dict = Depends(require_admin_elevated),
    db: aiosqlite.Connection = Depends(get_db),
):
    """List rooms with decrypted config (if X-Blob-Key header provided)."""
    rows = await db.execute_fetchall(
        "SELECT id, user_id, name, encrypted_config, config_iv, created_at, updated_at FROM rooms"
    )
    return [dict(r) for r in rows]


@router.get("/data/rooms/{room_id}/messages")
async def debug_messages(
    room_id: int,
    admin: dict = Depends(require_admin_elevated),
    db: aiosqlite.Connection = Depends(get_db),
):
    """List messages for a room (still encrypted — decryption requires blob key)."""
    rows = await db.execute_fetchall(
        "SELECT id, room_id, role, speaker, content, iv, created_at FROM messages WHERE room_id = ? ORDER BY id",
        (room_id,),
    )
    return [dict(r) for r in rows]


@router.get("/data/users")
async def debug_users(
    admin: dict = Depends(require_admin_elevated),
    db: aiosqlite.Connection = Depends(get_db),
):
    """List users (no password hashes or blob content)."""
    rows = await db.execute_fetchall(
        "SELECT id, username, role, totp_enabled, passkey_enabled, passkey_only_enabled, created_at FROM users"
    )
    return [dict(r) for r in rows]


@router.get("/data/state")
async def debug_state(
    admin: dict = Depends(require_admin_elevated),
    db: aiosqlite.Connection = Depends(get_db),
):
    """System state: DB size, user count, room count, message count."""
    user_count = (await db.execute_fetchall("SELECT COUNT(*) FROM users"))[0][0]
    room_count = (await db.execute_fetchall("SELECT COUNT(*) FROM rooms"))[0][0]
    msg_count = (await db.execute_fetchall("SELECT COUNT(*) FROM messages"))[0][0]
    char_count = (await db.execute_fetchall("SELECT COUNT(*) FROM characters"))[0][0]
    return {
        "users": user_count,
        "rooms": room_count,
        "messages": msg_count,
        "characters": char_count,
        "ssh_challenges_active": len(__import__("app.routers.ssh_auth", fromlist=["_ssh_challenges"])._ssh_challenges),
    }


# --- WebSocket: Interactive terminal ---

# AST safety check — block dangerous calls
_DANGER_NAMES = {"os", "subprocess", "sys", "shutil", "socket", "importlib"}
_DANGER_FUNCS = {"system", "popen", "exec", "eval", "compile", "__import__", "open"}

def _check_code_safety(code: str) -> str | None:
    """Check Python code for dangerous patterns. Returns error message or None if safe."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"Syntax error: {e}"

    for node in ast.walk(tree):
        # Block imports of dangerous modules
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name.split(".")[0]
                if mod in _DANGER_NAMES:
                    return f"Blocked: import of '{mod}' module"
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                mod = node.module.split(".")[0]
                if mod in _DANGER_NAMES:
                    return f"Blocked: import from '{mod}' module"
        # Block calls to dangerous functions
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in _DANGER_FUNCS:
                return f"Blocked: call to '{node.func.id}'"
            elif isinstance(node.func, ast.Attribute) and node.func.attr in _DANGER_FUNCS:
                return f"Blocked: call to '.{node.func.attr}'"

    return None


def _execute_python(code: str, local_vars: dict) -> tuple[str, bool]:
    """Execute Python code and return (output, is_error)."""
    # Try eval first (for expressions)
    try:
        result = eval(code, {"__builtins__": __builtins__}, local_vars)
        return str(result), False
    except SyntaxError:
        pass  # Not an expression, try exec

    # Exec with captured stdout/stderr
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    try:
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            exec(code, {"__builtins__": __builtins__}, local_vars)
        output = stdout_buf.getvalue()
        err = stderr_buf.getvalue()
        if err:
            return output + err, True
        return output or "(ok)", False
    except Exception:
        return traceback.format_exc(), True


@router.websocket("/terminal")
async def debug_terminal(websocket: WebSocket):
    """Interactive debug terminal via WebSocket.

    Protocol:
      Client -> Server: { "type": "exec", "code": "..." }
      Server -> Client: { "type": "output", "text": "..." }
      Server -> Client: { "type": "error", "text": "..." }
      Server -> Client: { "type": "system", "text": "..." }

    Built-in commands (prefixed with /):
      /sql <query>          — Execute raw SQL
      /state                — Show system state
      /rooms [user_id]      — List rooms
      /users                — List users
      /help                 — Show available commands
    """
    # Authenticate via query param token
    token = websocket.query_params.get("token", "")
    if not token:
        await websocket.close(code=4001, reason="Missing token")
        return

    from app.crypto import decode_jwt
    try:
        payload = decode_jwt(token)
    except Exception:
        await websocket.close(code=4001, reason="Invalid token")
        return

    if payload.get("role") != "admin" or payload.get("auth_level") != "elevated":
        await websocket.close(code=4003, reason="Elevated admin required")
        return

    await websocket.accept()
    await websocket.send_json({"type": "system", "text": "Debug terminal connected. Type /help for commands.\n"})

    # Shared state for the session
    local_vars: dict = {}
    db = await get_db().__anext__()

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "text": "Invalid JSON"})
                continue

            msg_type = msg.get("type", "")
            code = msg.get("code", "").strip()

            if not code:
                continue

            # Handle built-in commands
            if code.startswith("/"):
                await _handle_command(websocket, db, code, local_vars)
                continue

            # Safety check
            danger = _check_code_safety(code)
            if danger:
                await websocket.send_json({"type": "error", "text": danger})
                continue

            # Execute with timeout
            try:
                output, is_error = await asyncio.wait_for(
                    asyncio.to_thread(_execute_python, code, local_vars),
                    timeout=30,
                )
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "error", "text": "Execution timed out (30s limit)"})
                continue

            await websocket.send_json({
                "type": "error" if is_error else "output",
                "text": output,
            })

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error("Debug terminal error: %s", e)
    finally:
        await db.close()


async def _handle_command(websocket: WebSocket, db: aiosqlite.Connection, code: str, local_vars: dict):
    """Handle /command inputs."""
    parts = code.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else ""

    if cmd == "/help":
        await websocket.send_json({"type": "system", "text": (
            "Available commands:\n"
            "  /sql <query>       — Execute raw SQL\n"
            "  /state             — Show system state\n"
            "  /rooms [user_id]   — List rooms\n"
            "  /users             — List users\n"
            "  /help              — This message\n"
            "\nAny other input is executed as Python code.\n"
        )})

    elif cmd == "/sql":
        if not arg:
            await websocket.send_json({"type": "error", "text": "Usage: /sql <query>"})
            return
        # Block destructive SQL
        upper = arg.strip().upper()
        if any(upper.startswith(kw) for kw in ("DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "CREATE")):
            await websocket.send_json({"type": "error", "text": "Blocked: destructive SQL not allowed via debug terminal"})
            return
        try:
            rows = await db.execute_fetchall(arg)
            if not rows:
                await websocket.send_json({"type": "output", "text": "(0 rows)"})
            else:
                # Format as table
                cols = rows[0].keys() if hasattr(rows[0], "keys") else range(len(rows[0]))
                lines = ["\t".join(str(c) for c in cols), "-" * 60]
                for row in rows:
                    lines.append("\t".join(str(row[c]) for c in cols))
                await websocket.send_json({"type": "output", "text": "\n".join(lines)})
        except Exception as e:
            await websocket.send_json({"type": "error", "text": f"SQL error: {e}"})

    elif cmd == "/state":
        user_count = (await db.execute_fetchall("SELECT COUNT(*) FROM users"))[0][0]
        room_count = (await db.execute_fetchall("SELECT COUNT(*) FROM rooms"))[0][0]
        msg_count = (await db.execute_fetchall("SELECT COUNT(*) FROM messages"))[0][0]
        await websocket.send_json({"type": "output", "text": (
            f"Users: {user_count}\n"
            f"Rooms: {room_count}\n"
            f"Messages: {msg_count}\n"
        )})

    elif cmd == "/users":
        rows = await db.execute_fetchall("SELECT id, username, role, totp_enabled, passkey_enabled FROM users")
        lines = ["ID\tUsername\tRole\tTOTP\tPasskey", "-" * 50]
        for r in rows:
            lines.append(f"{r['id']}\t{r['username']}\t{r['role']}\t{r['totp_enabled']}\t{r['passkey_enabled']}")
        await websocket.send_json({"type": "output", "text": "\n".join(lines)})

    elif cmd == "/rooms":
        if arg:
            rows = await db.execute_fetchall("SELECT id, user_id, name, created_at FROM rooms WHERE user_id = ?", (int(arg),))
        else:
            rows = await db.execute_fetchall("SELECT id, user_id, name, created_at FROM rooms")
        if not rows:
            await websocket.send_json({"type": "output", "text": "(no rooms)"})
        else:
            lines = ["ID\tUser\tName\tCreated", "-" * 50]
            for r in rows:
                lines.append(f"{r['id']}\t{r['user_id']}\t{r['name']}\t{r['created_at']}")
            await websocket.send_json({"type": "output", "text": "\n".join(lines)})

    else:
        await websocket.send_json({"type": "error", "text": f"Unknown command: {cmd}. Type /help for available commands."})
```

- [ ] **Step 2: 挂载 debug 路由到 main.py**

在 `backend/app/main.py` import 行添加 `debug`：
```python
from app.routers import auth, users, providers, rooms, relay, admin, setup, characters, worldbooks, passkey, ssh_auth, debug
```

在路由挂载区域添加：
```python
app.include_router(debug.router,     prefix="/api/debug",        tags=["debug"])
```

- [ ] **Step 3: 确保 database.py 导出 async generator 兼容的 get_db**

检查 `backend/app/database.py` 的 `get_db()` 函数。WebSocket 不能使用 FastAPI 的 `Depends`，需要直接调用。确认 `get_db()` 是一个返回 `aiosqlite.Connection` 的 async generator。如果需要，在 `database.py` 中添加一个直接返回连接的辅助函数：

```python
async def get_db_connection() -> aiosqlite.Connection:
    """Get a direct database connection (for use outside FastAPI dependency injection)."""
    db = await aiosqlite.connect(_db_path)
    db.row_factory = aiosqlite.Row
    return db
```

在 `debug.py` 中将 `from app.database import get_db` 改为 `from app.database import get_db, get_db_connection`，并将 WebSocket 中的 `get_db().__anext__()` 替换为 `get_db_connection()`。

- [ ] **Step 4: 测试调试端点**

```bash
cd backend && python -m pytest tests/ -v --timeout=30 2>&1 | tail -30
```

- [ ] **Step 5: Commit**

```bash
git add backend/app/routers/debug.py backend/app/main.py backend/app/database.py
git commit -m "feat: add debug API with REST data access and WebSocket terminal"
```

---

## 任务 6: 前端 SSH 密钥管理 UI

**预计时间：15 分钟。依赖任务 4（需要 SSH API 端点）。**

**Files:**
- Modify: `frontend/src/views/AccountView.vue` — 新增 SSH 密钥管理区域

- [ ] **Step 1: 在 AccountView.vue 模板中添加 SSH 密钥卡片**

在 passkey card 之后（`</el-card>` 关闭标签之后），添加新的 el-card：

```html
    <!-- SSH Key Section (Admin only) -->
    <el-card v-if="isAdmin" class="mt-4">
      <template #header>
        <span class="font-bold">SSH 密钥认证</span>
      </template>
      <p class="text-sm mb-3" style="color: var(--theme-text-muted)">
        注册 SSH 公钥后，可通过私钥签名进行无密码管理认证（自动获得 elevated 权限）。
      </p>
      <div v-if="sshKeys.length > 0" class="mb-3">
        <div v-for="key in sshKeys" :key="key.fingerprint" class="flex items-center justify-between py-1">
          <div>
            <el-tag size="small" class="mr-2">{{ key.key_type }}</el-tag>
            <code class="text-xs" style="color: var(--theme-text-muted)">{{ key.fingerprint }}</code>
          </div>
          <el-button type="danger" size="small" link @click="removeSshKey(key.fingerprint)">删除</el-button>
        </div>
        <el-divider />
      </div>
      <div class="flex gap-2">
        <el-input v-model="newSshKey" type="textarea" :rows="3" placeholder="粘贴 SSH 公钥（ssh-ed25519 或 ssh-rsa）" class="flex-1" />
      </div>
      <el-button type="primary" class="mt-2" :loading="sshLoading" @click="registerSshKey">添加公钥</el-button>
    </el-card>
```

- [ ] **Step 2: 在 AccountView.vue script 中添加 SSH 密钥状态和方法**

在 script setup 部分添加：

```typescript
// SSH key state
const sshKeys = ref<{ fingerprint: string; key_type: string }[]>([])
const newSshKey = ref('')
const sshLoading = ref(false)

// Load SSH keys on mount (add to existing onMounted)
async function loadSshKeys() {
  try {
    sshKeys.value = await request('/auth/ssh/keys')
  } catch {}
}

async function registerSshKey() {
  if (!newSshKey.value.trim()) {
    ElMessage.warning('请输入 SSH 公钥')
    return
  }
  sshLoading.value = true
  try {
    const resp = await request('/auth/ssh/register', {
      method: 'POST',
      body: JSON.stringify({ key_content: newSshKey.value.trim() }),
    })
    ElMessage.success(`公钥已注册 (${resp.fingerprint})`)
    newSshKey.value = ''
    await loadSshKeys()
  } catch (e: any) {
    ElMessage.error('注册失败：' + (e.message || '未知错误'))
  } finally {
    sshLoading.value = false
  }
}

async function removeSshKey(fingerprint: string) {
  try {
    await ElMessageBox.confirm('确定删除此 SSH 公钥？', '确认')
  } catch { return }
  try {
    await request(`/auth/ssh/keys/${encodeURIComponent(fingerprint)}`, { method: 'DELETE' })
    ElMessage.success('已删除')
    await loadSshKeys()
  } catch (e: any) {
    ElMessage.error('删除失败：' + e.message)
  }
}
```

在现有的 `onMounted` 中追加 `await loadSshKeys()`。

- [ ] **Step 3: TypeScript 检查 + 构建**

```bash
cd frontend && npm run build
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/views/AccountView.vue
git commit -m "feat: add SSH key management UI for admin account page"
```

---

## 任务 7: Docker 构建 + 端到端验证

**预计时间：10 分钟。依赖所有前置任务。**

- [ ] **Step 1: 构建并部署**

```bash
cd frontend && npm run build
cd .. && docker compose build --no-cache && docker compose up -d
```

- [ ] **Step 2: 验证 SSH 认证端点**

```bash
# Check challenge endpoint exists
curl -s -X POST http://localhost:8000/api/auth/ssh/challenge \
  -H "Content-Type: application/json" \
  -d '{"fingerprint":"SHA256:test"}'
# Expected: 404 "Key not found"

# Check debug state endpoint requires auth
curl -s http://localhost:8000/api/debug/data/state
# Expected: 403 or 401

# Check passkey-only no longer requires admin
curl -s -X POST http://localhost:8000/api/auth/passkey-only/enable \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <non-admin-token>" \
  -d '{"blob_key":"dGVzdA=="}'
# Expected: 200 OK (not 403)
```

- [ ] **Step 3: 使用 Playwright 验证前端**

使用 Playwright 检查：
1. 登录后 Account 页面显示 SSH 密钥管理区域（admin 用户）
2. 非 admin 用户看到 passkey-only toggle

- [ ] **Step 4: 清理测试文件**

```bash
rm -f debug_*.mjs verify_*.mjs
```

- [ ] **Step 5: Final commit (if any fixups needed)**

```bash
git add -A
git commit -m "fix: end-to-end verification adjustments for SSH debug + passkey-all"
```

---

## 任务依赖图

```
任务 1 (Passkey后端)  ──┐
                        ├── 任务 7 (构建+验证)
任务 2 (Passkey前端)  ──┤
                        │
任务 3 (SSH工具模块)  ──→ 任务 4 (SSH API) ──→ 任务 5 (Debug API) ──┤
                                            └── 任务 6 (SSH前端)  ──┘
```

- 任务 1、2、3：**无依赖，可并行**
- 任务 4：依赖任务 3
- 任务 5、6：依赖任务 4，**可并行**
- 任务 7：依赖所有前置任务
