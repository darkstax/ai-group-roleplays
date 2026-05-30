# 设计文档：SSH 密钥调试接口 + 全用户 Passkey-Only 登录

日期：2026-05-30
状态：设计已批准

---

## 功能 1：SSH 密钥调试接口

### 目标

为管理员提供一个完整的远程调试能力，使用 SSH 密钥对进行 challenge-response 认证，验证通过后自动发放 elevated admin JWT。调试能力包括：
- **管理 API 调用**：用户管理、邀请码、系统状态等（与现有 admin API 等价，但通过 SSH 密钥认证）
- **交互式调试终端**：通过 WebSocket 执行 Python 表达式、SQL 查询、测试 relay、检查内存状态
- **数据明文操作**：绕过前端加密，直接读写角色卡、世界书、房间配置等明文数据

### 认证流程

```
客户端                                    服务端
  |                                         |
  |  1. POST /api/auth/ssh/challenge        |
  |  { "fingerprint": "SHA256:xxx" } ------>|
  |                                         |  生成 32 字节随机 nonce
  |  <---- { "challenge": "<base64>" }      |  存储 nonce (TTL 60s)
  |                                         |
  |  2. 客户端用私钥签名 challenge           |
  |     Ed25519: sign(challenge)             |
  |     RSA: sign(challenge, SHA256)         |
  |                                         |
  |  3. POST /api/auth/ssh/verify           |
  |  {                                      |
  |    "fingerprint": "SHA256:xxx",         |
  |    "signature": "<base64>"              |
  |  } ----------------------------------->|
  |                                         |  查找公钥 → 验证签名
  |  <---- { "token": "eyJ...", "role":... }|  发放 elevated JWT
  |                                         |
  |  4. 后续请求携带 elevated JWT            |
  |     (REST / WebSocket / 明文数据)        |
```

### 密钥管理

- 管理员在 Account 页面上传 SSH 公钥（`AccountView.vue` 新增 "SSH 密钥" 区域）
- 支持 Ed25519 和 RSA-SHA256 两种密钥类型
- 服务端存储：公钥原始内容 + SHA256 指纹 + 创建时间
- 同一用户可注册多个公钥（不同设备）

### 数据库变更

```sql
ALTER TABLE users ADD COLUMN ssh_public_keys TEXT DEFAULT '[]';
-- JSON array: [{ "key_content": "ssh-ed25519 AAAA...", "fingerprint": "SHA256:xxx", "created_at": "..." }]
```

### 新增 API 端点

| 端点 | 认证 | 说明 |
|------|------|------|
| `POST /api/auth/ssh/register` | JWT (get_current_user) | 注册 SSH 公钥 |
| `GET /api/auth/ssh/keys` | JWT (get_current_user) | 列出已注册公钥 |
| `DELETE /api/auth/ssh/keys/{fingerprint}` | JWT (get_current_user) | 删除公钥 |
| `POST /api/auth/ssh/challenge` | 无 | 请求 challenge（需提供 fingerprint） |
| `POST /api/auth/ssh/verify` | 无 | 验证签名，返回 elevated JWT |
| `WebSocket /api/debug/terminal` | elevated JWT | 交互式调试终端 |
| `GET /api/debug/data/{type}` | elevated JWT | 明文读取数据 |
| `PUT /api/debug/data/{type}/{id}` | elevated JWT | 明文写入数据 |

### 交互终端（WebSocket）

协议：JSON over WebSocket

```
客户端 → 服务端: { "type": "exec", "code": "print(1+1)" }
服务端 → 客户端: { "type": "output", "text": "2\n" }
服务端 → 客户端: { "type": "error", "text": "Traceback..." }
```

内置命令：
- `/sql SELECT * FROM users` — 直接执行 SQL
- `/relay <room_id>` — 测试指定房间的 relay
- `/state` — 显示系统状态（内存、连接数、数据库大小）
- `/users` — 快捷查看用户列表
- `/rooms [user_id]` — 查看房间列表

安全措施：
- 仅 elevated admin 可连接
- 执行超时 30 秒
- 禁止 `os.system`、`subprocess`、`exec`、`eval` 的直接调用（通过 AST 检查）
- WebSocket 心跳保活

### 明文数据操作

`GET /api/debug/data/{type}` 支持的 type：
- `characters` — 角色卡列表（含 card_text 明文）
- `worldbooks` — 世界书列表（含 entries_json 明文）
- `rooms` — 房间列表（解密 encrypted_config 返回明文 JSON）
- `messages/{room_id}` — 消息列表（解密 content）
- `users` — 用户列表（不含密码哈希和 blob 密文）

解密方案：管理员的 elevated JWT 关联其 user_id，服务端从数据库读取该管理员的 `encrypted_blob`。客户端在 WebSocket 连接建立时或 REST 请求 header `X-Blob-Key` 中传递 blob 加密密钥（base64），服务端用它解密管理员自己的数据（房间配置、消息等）。其他用户的加密数据不在此范围内——管理员只能明文访问自己名下的数据。

### 技术实现

- **密钥解析**：`cryptography` 库的 `ssh` 模块（已作为依赖安装）
- **签名验证**：`Ed25519PublicKey.verify()` / `RSAPublicKey.verify()`
- **Challenge 存储**：内存 dict，TTL 60 秒
- **WebSocket**：FastAPI 原生 WebSocket 支持
- **AST 检查**：Python `ast` 模块解析，拒绝危险调用

---

## 功能 2：Passkey-Only 登录对所有用户开放

### 目标

移除 passkey-only 模式的 admin-only 限制，允许任何已注册 passkey 的用户开启无密码登录。

### 变更范围

**后端 (`passkey.py`)：**
- `POST /api/auth/passkey-only/enable` — 移除 `user["role"] != "admin"` 检查
- `POST /api/auth/passkey-only/disable` — 移除 `user["role"] != "admin"` 检查
- 保留前提条件：用户必须先注册 passkey（`existing_creds` 检查不变）

**前端 (`AccountView.vue`)：**
- Passkey-Only 开关从"仅 admin 可见"改为"所有已注册 passkey 用户可见"
- 添加安全提示文案说明风险

### 安全考虑

- 用户需理解：开启 passkey-only = 服务端存储 blob 加密密钥
- Passkey 泄露 = 数据可被解密（这是现有设计，只是开放范围扩大）
- 前端在开启前显示确认对话框，明确说明风险

---

## 独立性说明

两个功能完全独立，可并行实现。共享的基础设施：
- 都依赖现有的 JWT 认证系统
- 都使用 `cryptography` 库
- 都涉及 `users` 表变更
