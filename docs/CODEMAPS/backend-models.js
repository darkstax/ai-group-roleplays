/**
 * backend-models — Pydantic 模型 + 数据库 DDL
 *
 * 涉及文件:
 *   backend/app/models.py   请求/响应模型定义
 *   backend/app/schema.sql  SQLite DDL 建表语句
 */

// ─── models.py ────────────────────────────────────────────────────────────
export const MODELS = {
  file: 'backend/app/models.py',
  purpose: 'FastAPI Pydantic 请求/响应模型',
  schemas: {
    Auth: [
      'RegisterRequest          — username, password, invite_code, encrypted_blob, salt, iv',
      'LoginRequest             — username, password',
      'LoginResponse            — token, encrypted_blob, salt, iv, role, totp_enabled, passkey_enabled',
      'TotpLoginRequest         — username, code',
      'TotpSetupRequest         — secret, code',
      'AdminUpgradeRequest      — method("totp"|"passkey"|"password"), code?, password?, passkey_credential?',
      'PasskeyLoginVerifyRequest— username="", credential:dict, user_id?',
      'SelfRecoveryRequest      — username, recovery_key, new_encrypted_blob, salt, iv',
    ],
    Users: [
      'BlobUpdateRequest        — encrypted_blob, salt, iv',
      'PasswordChangeRequest    — old_password, new_password, new_encrypted_blob, salt, iv',
    ],
    Rooms: [
      'RoomCreateRequest        — name, encrypted_config, config_iv',
      'RoomUpdateRequest        — name?, encrypted_config?, config_iv?',
      'MessageCreateRequest     — content, iv, speaker="用户", role="user"',
      'RoomResponse             — id, user_id, name, encrypted_config, config_iv, created_at, updated_at',
      'MessageResponse          — id, room_id, role, speaker, content, iv, created_at',
    ],
    Admin: [
      'InviteCreateRequest      — expires_in_days=7',
      'RecoveryRequest          — user_id',
      'RecoveryResetRequest     — recovery_key, new_encrypted_blob, salt, iv',
    ],
    SSH: [
      'SSHRegisterRequest       — key_content',
      'SSHChallengeRequest      — fingerprint',
      'SSHVerifyRequest         — fingerprint, signature',
    ],
    Setup: [
      'SetupInitRequest         — token, username, password, encrypted_blob, salt, iv',
    ],
    Providers: [
      'ModelFetchRequest        — base_url, api_key',
    ],
    Frontend: [
      'FrontendStatusResponse   — file_count, total_size_mb, last_modified?, files[]',
    ],
  },
};

// ─── schema.sql ───────────────────────────────────────────────────────────
export const SCHEMA = {
  file: 'backend/app/schema.sql',
  purpose: 'SQLite DDL（CREATE TABLE IF NOT EXISTS）',
  tables: {
    users: {
      primaryKey: 'id INTEGER AUTOINCREMENT',
      columns: [
        'username TEXT UNIQUE NOT NULL',
        'password_hash TEXT',
        'role TEXT DEFAULT "user"',
        'totp_secret TEXT, totp_enabled INTEGER DEFAULT 0',
        'passkey_credentials TEXT DEFAULT "[]"',
        'passkey_enabled INTEGER DEFAULT 0',
        'encrypted_blob TEXT NOT NULL DEFAULT "{}"',
        'salt TEXT NOT NULL, iv TEXT NOT NULL',
        'encrypted_recovery_key TEXT',
        'ssh_public_keys TEXT DEFAULT "[]"',
        'created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP',
        'updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP',
      ],
      runtimeAdded: ['passkey_only_enabled', 'passkey_encrypted_blob_key'],
    },
    invite_codes: {
      columns: ['code TEXT UNIQUE NOT NULL', 'used_by INTEGER REFERENCES users(id)', 'is_used INTEGER DEFAULT 0', 'created_at TIMESTAMP', 'expires_at TIMESTAMP'],
    },
    rooms: {
      columns: ['user_id INTEGER REFERENCES users(id)', 'name TEXT NOT NULL', 'encrypted_config TEXT NOT NULL', 'config_iv TEXT NOT NULL', 'created_at TIMESTAMP', 'updated_at TIMESTAMP'],
    },
    messages: {
      columns: ['room_id INTEGER REFERENCES rooms(id)', 'role TEXT NOT NULL', 'speaker TEXT NOT NULL', 'content TEXT NOT NULL', 'iv TEXT NOT NULL', 'created_at TIMESTAMP'],
      indexes: ['idx_messages_room_id ON messages(room_id)'],
    },
    world_books: {
      columns: ['user_id INTEGER REFERENCES users(id)', 'name TEXT NOT NULL', 'description TEXT DEFAULT ""', 'entries_json TEXT NOT NULL DEFAULT "[]"', 'created_at TIMESTAMP', 'updated_at TIMESTAMP'],
    },
    characters: {
      columns: ['user_id INTEGER REFERENCES users(id)', 'name TEXT NOT NULL', 'card_text TEXT NOT NULL', 'model TEXT DEFAULT ""', 'temperature REAL DEFAULT 0.7', 'avatar_url TEXT DEFAULT ""', 'created_at TIMESTAMP', 'updated_at TIMESTAMP'],
    },
  },
};
