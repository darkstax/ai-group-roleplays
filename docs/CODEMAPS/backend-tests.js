/**
 * backend-tests — 后端测试
 *
 * 涉及文件:
 *   backend/tests/conftest.py           测试 fixtures
 *   backend/tests/test_crypto.py        crypto 模块测试
 *   backend/tests/test_relay_engine.py  接力引擎测试
 *   backend/tests/test_ai_client.py     AI 客户端测试
 *   backend/tests/test_ssh_auth.py      SSH 认证测试
 */

// ─── conftest.py ──────────────────────────────────────────────────────────
export const CONFTEST = {
  file: 'backend/tests/conftest.py',
  purpose: 'pytest fixtures — 临时 SQLite 数据库 + FastAPI TestClient',
  fixtures: [
    'app — 覆盖 get_db() dependency 为临时 SQLite',
    '临时 DB 自动执行 schema.sql + migrations，测试后清理',
  ],
};

// ─── test_crypto.py ───────────────────────────────────────────────────────
export const TEST_CRYPTO = {
  file: 'backend/tests/test_crypto.py',
  coverage: [
    'bcrypt: hash_password / verify_password',
    'JWT: create_jwt / decode_jwt / 过期 / 错误token',
    'AES-GCM: encrypt_admin_master / decrypt_admin_master 往返',
    'TOTP: generate_totp_secret / verify_totp / generate_totp_uri',
    'recovery_key: generate_recovery_key',
    'passkey blob key: encrypt_blob_key_for_passkey / decrypt_blob_key_for_passkey 往返',
  ],
  framework: 'pytest',
};

// ─── test_relay_engine.py ─────────────────────────────────────────────────
export const TEST_RELAY_ENGINE = {
  file: 'backend/tests/test_relay_engine.py',
  coverage: ['execute_relay 消息构建逻辑', '角色上下文隔离', '@mention 覆盖 relay_order'],
};

// ─── test_ai_client.py ────────────────────────────────────────────────────
export const TEST_AI_CLIENT = {
  file: 'backend/tests/test_ai_client.py',
  coverage: ['build_request_body 结构验证', 'thinking 模式 body 格式'],
};

// ─── test_ssh_auth.py ─────────────────────────────────────────────────────
export const TEST_SSH_AUTH = {
  file: 'backend/tests/test_ssh_auth.py',
  coverage: [
    'parse_ssh_public_key: Ed25519 / RSA-2048 / 无效key',
    'compute_fingerprint: SHA256 格式',
    'verify_ssh_signature: Ed25519 有效/无效签名，RSA 签名',
  ],
};

export const TEST_SUMMARY = {
  totalFiles: 5,
  framework: 'pytest + pytest-asyncio',
  runCommand: 'cd backend && python -m pytest tests/ -v',
  note: 'conftest 使用 dependency override 替换 SQLite，不需要实际的 data/ 目录',
};
