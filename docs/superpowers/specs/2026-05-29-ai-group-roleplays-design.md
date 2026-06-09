# AI Group Roleplays - Design Spec

**Date**: 2026-05-29
**Status**: Draft - Pending Review

---

## 1. Overview

### 1.1 What

一个多 AI 群聊角色扮演平台。用户导入标准提示词和角色卡后，多个 AI 角色在群聊界面中按接力顺序发言，各自保持独立上下文，不串戏。

### 1.2 Why

现有产品各有不足：Character.AI 封闭不支持自备 API Key；SillyTavern 配置复杂面向硬核用户。本产品定位：**比 SillyTavern 简单，比 Character.AI 开放**，自备 Key、自备角色卡的轻量群聊工具。

### 1.3 Key Constraints

- 服务器：腾讯云 Lighthouse 2C/2G，已有 AstrBot/Vaultwarden/NapCat 等服务
- 所有服务通过 EdgeOne CDN + Nginx 反代，不暴露端口
- 用户自备 API Key，平台不承担费用
- 数据全加密：聊天内容、API Key、角色卡配置在服务端均为密文
- 管理员三要素认证（密码/TOTP/Passkey）

---

## 2. Architecture

### 2.1 整体架构

```
用户浏览器
  │
  ├─ 注册/登录 → 密码派生加密密钥 → 解密 blob
  ├─ 加密 {API Key, 角色卡, 系统提示词} → 上传密文
  │
  ▼
EdgeOne CDN → Nginx 反代 → FastAPI (单 Docker 容器)
  │
  ├── /api/auth       注册(邀请码) / 登录 / TOTP / Passkey
  ├── /api/users      用户配置(加密 blob CRUD)
  ├── /api/rooms      聊天房间管理
  ├── /api/relay      接力引擎(核心)
  ├── /api/providers  默认提供商列表(只读)
  ├── /api/admin      管理员功能(邀请码/用户管理/恢复密钥)
  └── /*              Vue SPA 静态文件(由 FastAPI 托管)
       │
       └── SQLite (data/chat.db)
```

### 2.2 技术栈

| 层 | 选型 | 理由 |
|---|------|------|
| 后端 | Python FastAPI | 生态丰富，AI 调用库成熟，内存占用低(~80-120MB) |
| 数据库 | SQLite (via aiosqlite) | 零配置，适合 2C/2G，后续可迁移 PostgreSQL |
| 前端 | Vue 3 + Vite + Tailwind CSS + Element Plus | 参考 AstrBot 风格，组件丰富，构建后由 FastAPI 托管 |
| AI 调用 | httpx + OpenAI 兼容接口 | 覆盖 DeepSeek/智谱/Moonshot/通义等主流模型 |
| 认证 | bcrypt + JWT + WebAuthn + TOTP | 三要素认证体系 |
| 加密 | Web Crypto API (前端) + cryptography (后端) | PBKDF2 + AES-256-GCM |
| 部署 | Docker + Nginx + EdgeOne | 与现有服务一致 |

### 2.3 项目目录结构

```
AI_Group_Roleplays/
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI 入口
│   │   ├── config.py             # 配置管理
│   │   ├── database.py           # SQLite 连接
│   │   ├── models/               # 数据模型
│   │   │   ├── user.py
│   │   │   ├── room.py
│   │   │   ├── message.py
│   │   │   └── invite.py
│   │   ├── routers/              # API 路由
│   │   │   ├── auth.py           # 登录/注册/TOTP/Passkey
│   │   │   ├── users.py          # 用户配置
│   │   │   ├── rooms.py          # 房间 CRUD
│   │   │   ├── relay.py          # 接力引擎
│   │   │   ├── providers.py      # 提供商列表
│   │   │   └── admin.py          # 管理员功能
│   │   ├── services/             # 业务逻辑
│   │   │   ├── crypto.py         # 加解密服务
│   │   │   ├── relay_engine.py   # 接力引擎核心
│   │   │   └── ai_client.py      # AI API 调用
│   │   └── middleware/           # 中间件
│   │       ├── auth.py           # JWT 验证
│   │       └── error.py          # 错误处理
│   ├── config/
│   │   └── providers.json        # 默认 API 提供商配置
│   ├── migrations/               # 数据库迁移
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── views/                # 页面
│   │   ├── components/           # 组件
│   │   ├── stores/               # Pinia 状态管理
│   │   ├── composables/          # 加密/认证等复用逻辑
│   │   ├── router/               # Vue Router
│   │   └── assets/
│   ├── package.json
│   └── vite.config.ts
├── docs/
│   └── superpowers/specs/
│       └── 2026-05-29-ai-group-roleplays-design.md
├── docker-compose.yml
└── README.md
```

### 2.4 部署方式

```
Nginx 反代配置:
  chat.example.com → 127.0.0.1:8000 (FastAPI)

Docker 容器:
  ai-group-chat (端口 8000)
  数据卷: ./data → /app/data (SQLite + providers.json)

EdgeOne 加速域名:
  chat.example.com → CNAME → EdgeOne
```

---

## 3. Data Models

### 3.1 users 表

```sql
CREATE TABLE users (
  id                    INTEGER PRIMARY KEY AUTOINCREMENT,
  username              TEXT UNIQUE NOT NULL,
  password_hash         TEXT,                -- bcrypt, 可为空(仅 Passkey 用户)
  role                  TEXT DEFAULT 'user', -- 'user' | 'admin'

  -- TOTP
  totp_secret           TEXT,                -- 加密存储
  totp_enabled          BOOLEAN DEFAULT FALSE,

  -- Passkey (WebAuthn)
  passkey_credentials   TEXT,                -- JSON 数组, 支持多个设备
  passkey_enabled       BOOLEAN DEFAULT FALSE,

  -- 用户加密数据
  encrypted_blob        TEXT NOT NULL,        -- AES-GCM 密文
  salt                  TEXT NOT NULL,        -- PBKDF2 盐
  iv                    TEXT NOT NULL,        -- AES-GCM IV

  -- 恢复密钥
  encrypted_recovery_key TEXT,               -- 管理员主密钥加密

  created_at            DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at            DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### 3.2 invite_codes 表

```sql
CREATE TABLE invite_codes (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  code        TEXT UNIQUE NOT NULL,
  used_by     INTEGER REFERENCES users(id),
  is_used     BOOLEAN DEFAULT FALSE,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  expires_at  DATETIME
);
```

### 3.3 rooms 表

```sql
CREATE TABLE rooms (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id           INTEGER NOT NULL REFERENCES users(id),
  name              TEXT NOT NULL,           -- 房间名，不加密(方便列表展示)
  encrypted_config  TEXT NOT NULL,           -- AES-GCM 密文
  config_iv         TEXT NOT NULL,
  created_at        DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at        DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### 3.4 messages 表

```sql
CREATE TABLE messages (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  room_id     INTEGER NOT NULL REFERENCES rooms(id),
  role        TEXT NOT NULL,             -- 'user' | 'assistant'
  speaker     TEXT NOT NULL,             -- '用户' | '毒舌姐' | '学弟' ... (不加密)
  content     TEXT NOT NULL,             -- AES-GCM 密文
  iv          TEXT NOT NULL,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_messages_room_id ON messages(room_id);
```

### 3.5 加密 blob 明文结构

**users.encrypted_blob** 解密后：

```json
{
  "api_keys": {
    "deepseek": "sk-xxx",
    "zhipu": "sk-yyy",
    "custom_0": "sk-zzz"
  },
  "custom_providers": [
    {
      "id": "custom_0",
      "name": "我的代理",
      "base_url": "https://proxy.example.com/v1",
      "models": ["gpt-4o"]
    }
  ],
  "characters": [
    {
      "id": "char_1",
      "name": "毒舌姐",
      "description": "一个毒舌但内心温柔的御姐",
      "personality": "直接、犀利、偶尔毒舌、内心温柔",
      "scenario": "现代都市合租公寓",
      "first_message": "哟，新来的？别把东西放我桌上。",
      "examples": "...",
      "tags": ["御姐", "毒舌"]
    }
  ],
  "world_books": [
    {
      "id": "wb_1",
      "name": "合租公寓世界观",
      "entries": [
        {
          "key": ["公寓", "房间", "合租"],
          "content": "这是一间位于市中心的三居室公寓...",
          "priority": 10
        }
      ]
    }
  ]
}
```

角色卡和世界书存在用户 blob 中，作为用户级的可复用库。房间配置中通过 `character_id` 和 `world_book_id` 引用这些条目，不重复存储。

### 3.6 rooms.encrypted_config 解密后

```json
{
  "system_prompt": "你是一个角色扮演AI，用第一人称说话，禁止OOC...",
  "characters": [
    {
      "id": "a",
      "character_id": "char_1",       // 引用用户 blob 中的角色卡
      "avatar": "🔥",
      "world_book_id": "wb_1",        // 引用用户 blob 中的世界书
      "provider_id": "deepseek",
      "model": "deepseek-chat"
    },
    {
      "id": "b",
      "character_id": "char_2",
      "avatar": "🌿",
      "world_book_id": "wb_1",
      "provider_id": "zhipu",
      "model": "glm-4-flash"
    }
  ],
  "relay_order": ["a", "b"],
  "history_depth": 4,
  "auto_relay": true
}
```

房间通过 `character_id` 引用用户 blob 中的角色卡，通过 `world_book_id` 引用世界书，不重复存储。接力引擎在构建 messages 时，从 blob 中读取对应角色卡和世界书内容注入上下文。

---

## 4. API Provider System

### 4.1 两层设计

**默认提供商**：服务端 `config/providers.json`，所有用户共享，不含 Key。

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
        {"id": "qwen-turbo", "name": "通义千问 Turbo"}
      ]
    }
  ]
}
```

**用户私有数据**：加密 blob 中存储 API Key 和自定义提供商。

### 4.2 角色绑定

每个房间中的每个角色可以绑定不同的提供商和模型。比如毒舌姐用 DeepSeek V3，学弟用 GLM-4 Flash。用户为每个提供商填写的 Key 存在加密 blob 中。

---

## 5. Relay Engine (接力引擎)

### 5.1 核心原则

- 每个 AI 维护独立的 `messages[]` 数组
- **别人的话全是 `user` 角色 + 名字标签，只有自己的话是 `assistant`**
- 接力顺序由 `relay_order` 字段定义
- 默认上下文窗口 `history_depth = 4`

### 5.2 消息拼接逻辑

AI-a (毒舌姐) 的 messages 数组：

```json
[
  {"role": "system", "content": "标准提示词\n\n你扮演：毒舌姐\n角色设定：..."},
  {"role": "assistant", "content": "（a 最近 history_depth 条自己的输出）"},
  {"role": "user", "content": "【用户】：今天天气真好"},
  {"role": "user", "content": "【学弟】：是呀姐姐，阳光很舒服呢"}
]
```

AI-b (学弟) 的 messages 数组（a 回复后触发）：

```json
[
  {"role": "system", "content": "标准提示词\n\n你扮演：学弟\n角色设定：..."},
  {"role": "assistant", "content": "（b 最近 history_depth 条自己的输出）"},
  {"role": "user", "content": "【用户】：今天天气真好"},
  {"role": "user", "content": "【毒舌姐】：就这？这点阳光就把你乐成这样？"}
]
```

### 5.3 接力流程 (auto_relay = true)

```
用户发送 "今天天气真好"
    │
    ▼
① 服务器收到，存一条加密消息 (speaker: 用户)
    │
    ▼
② 构建 AI-a 的 messages → 调用 AI API (流式)
    │
    ├── 成功 → 存消息(speaker: 毒舌姐) → SSE 推送给前端
    │         │
    │         ▼
    │   ③ 构建 AI-b 的 messages (已包含 a 的回复) → 调用 AI API
    │         │
    │         ├── 成功 → 存消息 → SSE 推送 → 本轮结束
    │         └── 失败 → 跳过 b，通知前端 "学弟回复失败"
    │
    └── 失败 → 通知前端 "毒舌姐回复失败"，整轮中断，不触发 b
```

### 5.4 手动模式 (auto_relay = false)

用户发完消息后，每个角色旁边出现 [让它说话] 按钮，用户点哪个哪个接话。

### 5.5 错误处理

| 场景 | 处理 |
|------|------|
| API 超时 (30s) | 中断本轮，前端显示"XX 回复超时" |
| API 返回错误码 | 中断本轮，前端显示错误信息 |
| 内容过滤/空回复 | 中断本轮，标记该条为失败 |
| 用户在接力中途发新消息 | 排队等待当前轮结束后再触发 |

### 5.6 流式输出 (SSE)

```
event: token
data: {"speaker": "毒舌姐", "delta": "就"}

event: token
data: {"speaker": "毒舌姐", "delta": "这"}

event: turn_done
data: {"speaker": "毒舌姐"}

event: token
data: {"speaker": "学弟", "delta": "是"}

event: turn_done
data: {"speaker": "学弟"}

event: round_done
data: {}
```

---

## 6. Authentication & Encryption

### 6.1 用户认证体系

#### 普通用户

- 登录方式：用户名 + 密码
- JWT 有效期：2 小时

#### 管理员

- 三个认证要素：密码、TOTP、Passkey
- **普通操作**：三选一即可登录
- **管理员操作**：需要两个不同要素（逐步升级）
- **恢复要素**：任意两个可以重置第三个

### 6.2 管理员三要素规则

```
登录：密码 / TOTP / Passkey 三选一
升级到管理员模式：选择一个"未被使用过的"要素完成二次验证
重置要素：已持有任意两个 → 可重置第三个
```

| 场景 | 操作 |
|------|------|
| 忘了密码 | Passkey 登录 + TOTP 升级 → 重置密码 |
| 丢了 Passkey | 密码登录 + TOTP 升级 → 重新注册 Passkey |
| 丢了手机(TOTP) | 密码登录 + Passkey 升级 → 重新绑定 TOTP |
| 三样全丢 | 找另一管理员用恢复密钥重置(单管理员则无法恢复) |

### 6.3 JWT 设计

```json
// 普通登录
{
  "sub": "user_id",
  "role": "admin",
  "auth_level": "normal",
  "auth_method": "password",
  "exp": 1748500000
}

// 升级到管理员模式
{
  "sub": "user_id",
  "role": "admin",
  "auth_level": "elevated",
  "auth_methods": ["password", "totp"],
  "exp": 1748500000
}
```

前端路由守卫：访问 `/admin/*` 时检查 `auth_level`，`normal` 则弹升级弹窗。

### 6.4 加密方案

#### 客户端加密 (Web Crypto API)

```
注册/改密码时：
  密码 + salt → PBKDF2 (100000 iterations) → 256-bit 密钥 K
  随机 IV → AES-GCM(K, IV, plaintext) → 密文
  存储：encrypted_blob + salt + iv
```

#### Session 管理 (方案 B)

```
登录成功后：
  密码 → PBKDF2 → 派生密钥 → sessionStorage 存储
  encrypted_blob + salt + iv → localStorage

页面刷新时：
  sessionStorage 读密钥 + localStorage 读 blob → 直接解密
  不需要重新输入密码

关闭标签页：
  sessionStorage 自动清空 → 密钥丢失 → 下次需要重新登录
```

#### API Key 传输

```
调用 AI 时：
  前端将 API Key 放在 X-Api-Key Header → 发给服务器
  服务器用该 Key 调用 AI API → 返回结果
  服务器不存储 Key，请求结束后丢弃
```

### 6.5 恢复密钥机制

```
注册/改密码时：
  ① 系统随机生成 256-bit 恢复密钥 K2
  ② blob 同时用 K1(密码派生) 和 K2 加密
  ③ K2 用管理员主密钥加密后存入数据库

密码丢失时：
  ① 管理员用其他两个要素升级到管理员模式
  ② 管理员主密钥解密出恢复密钥 K2
  ③ K2 交给用户(安全渠道)
  ④ 用户输入 K2 → 解密 blob → 设置新密码
  ⑤ 系统用新密码重新加密 blob，生成新恢复密钥
```

---

## 7. Frontend UI

### 7.1 布局 (参考 AstrBot 风格)

```
┌──────────┬─────────────────────────────────────────────┐
│          │  页面标题区域                                │
│  Logo    │─────────────────────────────────────────────│
│          │                                             │
│ ─ 导航 ─ │  主内容区（根据左侧导航切换）               │
│          │                                             │
│ 仪表盘   │  仪表盘：状态卡片 + 系统日志                │
│          │                                             │
│ 房间管理 │  房间管理：房间列表 → 点进去是聊天界面       │
│  ├ 房间  │            提示词模板管理                    │
│  └ 提示词│                                             │
│          │  角色库：角色卡列表（卡片式）+ 世界书列表    │
│ 角色库   │                                             │
│  ├ 角色卡│  提供商管理：API 配置 + 已填 Key 列表       │
│  └ 世界书│                                             │
│          │  系统管理(管理员)：邀请码 + 用户管理         │
│ 提供商   │                                             │
│  ├ API配置│  个人设置：安全要素管理 + API Key 配置      │
│  └ 模型  │                                             │
│          │                                             │
│ 系统管理 │                                             │
│  ├ 邀请码│                                             │
│  └ 账号  │                                             │
│          │                                             │
│ 用户名 ▼ │                                             │
└──────────┴─────────────────────────────────────────────┘
```

### 7.2 路由规划

| 路由 | 页面 | 权限 |
|------|------|------|
| `/login` | 登录页 | 公开 |
| `/register` | 注册页(需邀请码) | 公开 |
| `/` | 仪表盘 | 登录后 |
| `/rooms` | 房间列表 | 登录后 |
| `/rooms/:id` | 聊天界面 | 登录后 |
| `/rooms/:id/settings` | 房间设置 | 登录后 |
| `/library/characters` | 角色卡库 | 登录后 |
| `/library/worldbooks` | 世界书库 | 登录后 |
| `/providers` | API 提供商配置 | 登录后 |
| `/admin/setup` | 管理员安全设置(首次绑定) | 管理员 |
| `/admin/invites` | 邀请码管理 | 管理员(已升级) |
| `/admin/users` | 用户管理 + 密码恢复 | 管理员(已升级) |
| `/settings/account` | 个人设置 | 登录后 |

### 7.3 聊天界面

```
┌──────────────────────────────────────────────────┐
│  毒舌姐和学弟的群聊    [⚙ 设置]  [auto/手动]     │
├──────────────────────────────────────────────────┤
│                                                  │
│  👤 用户  12:30                                  │
│  ┌──────────────────────────────────────┐       │
│  │ 今天天气真好                          │       │
│  └──────────────────────────────────────┘       │
│                                                  │
│  🔥 毒舌姐  12:30                                │
│  ┌──────────────────────────────────────┐       │
│  │ 就这？这点阳光就把你乐成这样？        │       │
│  └──────────────────────────────────────┘       │
│                                                  │
│  🌿 学弟  12:31                                  │
│  ┌──────────────────────────────────────┐       │
│  │ 姐姐别这样嘛，阳光确实很舒服呀~       │       │
│  └──────────────────────────────────────┘       │
│                                                  │
├──────────────────────────────────────────────────┤
│  [输入消息...]                       [发送]      │
│                                                  │
│  接力状态：毒舌姐 ████████░░ 学弟 等待中         │
└──────────────────────────────────────────────────┘
```

### 7.4 角色卡格式

```json
{
  "name": "毒舌姐",
  "description": "一个毒舌但内心温柔的御姐",
  "personality": "直接、犀利、偶尔毒舌、内心温柔",
  "scenario": "现代都市合租公寓",
  "first_message": "哟，新来的？别把东西放我桌上。",
  "examples": ["..."],
  "tags": ["御姐", "毒舌"]
}
```

### 7.5 世界书格式

```json
{
  "name": "合租公寓世界观",
  "entries": [
    {
      "key": ["公寓", "房间", "合租"],
      "content": "这是一间位于市中心的三居室公寓...",
      "priority": 10
    },
    {
      "key": ["毒舌姐", "林姐"],
      "content": "林姐是公寓最老的住户，职业是编辑...",
      "priority": 5
    }
  ]
}
```

世界书条目在对话中按关键词自动注入到 AI 上下文。

---

## 8. Login Pages

### 8.1 普通用户登录

```
┌──────────────────────────────────────┐
│                                      │
│           AI Group Roleplays         │
│                                      │
│  用户名  [___________________]       │
│  密码    [___________________]       │
│                                      │
│           [登录]                      │
│                                      │
│  没有账号？[注册]                     │
│                                      │
└──────────────────────────────────────┘
```

### 8.2 管理员登录 (三选一)

```
┌──────────────────────────────────────────────┐
│                                              │
│           管理员登录                         │
│                                              │
│  方式一：用户名 + 密码                       │
│  用户名  [___________________]               │
│  密码    [___________________]  [登录]       │
│                                              │
│  ────────── 或 ──────────                    │
│                                              │
│  方式二：Passkey 通行密钥        [登录]      │
│  （指纹/面部/硬件 Key）                      │
│                                              │
│  ────────── 或 ──────────                    │
│                                              │
│  方式三：用户名 + TOTP 动态码                 │
│  用户名  [___________________]               │
│  TOTP码  [______]               [登录]       │
│                                              │
└──────────────────────────────────────────────┘
```

### 8.3 管理员升级弹窗

```
┌──────────────────────────────────────────┐
│  请完成二次验证以进入管理员面板          │
│                                          │
│  (登录时使用了密码，可选以下方式)        │
│                                          │
│  [使用 Passkey]        [使用 TOTP]       │
│                                          │
│             [取消]                        │
└──────────────────────────────────────────┘
```

### 8.4 管理员首次设置

```
┌──────────────────────────────────────────────┐
│  管理员安全设置（必须完成才能使用管理功能）  │
│                                              │
│  ① TOTP 双因素认证    ✅ 已绑定 / ❌ 未绑定 │
│     扫描二维码 → 输入验证码确认              │
│                                              │
│  ② Passkey 通行密钥   ✅ 已绑定 / ❌ 未绑定 │
│     [添加 Passkey]                           │
│                                              │
│  两项都完成后自动解锁管理功能                │
└──────────────────────────────────────────────┘
```

---

## 9. Deployment

### 9.1 Docker

```yaml
# docker-compose.yml
version: '3.8'
services:
  ai-group-chat:
    build: .
    container_name: ai-group-chat
    restart: unless-stopped
    ports:
      - "127.0.0.1:8000:8000"
    volumes:
      - ./data:/app/data
    environment:
      - SECRET_KEY=${SECRET_KEY}
      - ADMIN_SETUP_TOKEN=${ADMIN_SETUP_TOKEN}
```

### 9.2 Nginx

```nginx
server {
    listen 443 ssl;
    server_name chat.example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # SSE 支持
        proxy_buffering off;
        proxy_cache off;
        proxy_set_header Connection '';
        proxy_http_version 1.1;
        chunked_transfer_encoding off;
    }
}
```

### 9.3 EdgeOne

- 添加加速域名 `chat.example.com`
- DNSPod 添加 CNAME 记录
- 申请免费 SSL 证书

---

## 10. Open Questions

1. **管理员主密钥**：用于加密恢复密钥。建议存为环境变量，不存数据库。如果服务器迁移需要手动带过去。
2. **数据库迁移**：初期用 SQLite 的简单 schema，后续增长后考虑迁移 PostgreSQL。迁移方案待定。
3. **并发处理**：2C/2G 服务器，接力引擎的 AI 调用是 I/O 密集型。FastAPI + asyncio 应该能处理合理的并发量，但需要限流机制防止滥用。
4. **消息搜索**：内容加密后无法在服务端做全文搜索。需要客户端解密后本地搜索，或考虑本地加密索引方案。
5. **首次管理员**：部署时不直接上域名，仅以 IP:端口暴露服务。系统自动生成一个一次性管理员设置链接（如 `http://IP:8000/setup?token=xxxxxxxx`），访问后创建首位管理员账号（用户名+密码），并强制绑定 TOTP + Passkey。token 一次性使用后立即失效。首位管理员创建完成后，再配置域名和 EdgeOne 加速。
