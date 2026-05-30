/**
 * backend-crypto — 加密解密、JWT、TOTP、SSH 验证
 *
 * 涉及文件:
 *   backend/app/crypto.py     服务端加密（bcrypt, JWT, TOTP, AES-GCM, 恢复密钥, passkey-only blob key）
 *   backend/app/ssh_verify.py SSH 公钥解析与签名验证
 */

// ─── crypto.py ────────────────────────────────────────────────────────────
export const CRYPTO = {
  file: 'backend/app/crypto.py',
  purpose: '所有服务端加密操作',
  functions: [
    { name: 'hash_password(pw)',              desc: 'bcrypt 哈希',                                                    usedBy: ['auth.register', 'auth.change_password'] },
    { name: 'verify_password(pw, hashed)',    desc: 'bcrypt 验证',                                                    usedBy: ['auth.login', 'auth.admin_upgrade'] },
    { name: 'create_jwt(payload)',            desc: '生成 HS256 JWT，含 exp',                                          usedBy: ['auth.login', 'passkey_login_verify', 'ssh_verify'] },
    { name: 'decode_jwt(token)',              desc: '验证 JWT → payload dict',                                        usedBy: ['deps.get_current_user'] },
    { name: 'encrypt_admin_master(p, key)',   desc: 'AES-256-GCM 加密（SHA256派生密钥）',                              usedBy: ['admin.generate_recovery_key'] },
    { name: 'decrypt_admin_master(enc, key)', desc: 'AES-256-GCM 解密',                                               usedBy: ['admin.reset_with_recovery', 'auth.self_recovery'] },
    { name: 'generate_totp_secret()',         desc: 'pyotp.random_base32()',                                          usedBy: ['auth.get_totp_uri'] },
    { name: 'verify_totp(secret, code)',      desc: 'TOTP 验证（窗口±1）',                                            usedBy: ['auth.setup_totp', 'auth.login_totp', 'auth.admin_upgrade'] },
    { name: 'generate_totp_uri(secret, user)',desc: 'otpauth:// URI 生成',                                            usedBy: ['auth.get_totp_uri'] },
    { name: 'generate_recovery_key()',        desc: '生成 32 字节随机恢复密钥（base64url）',                           usedBy: ['admin.generate_user_recovery_key'] },
    { name: 'encrypt_blob_key_for_passkey()', desc: 'PBKDF2(server_secret, user-{id}) → AES-256-GCM 加密 blob key',   usedBy: ['passkey.enable_passkey_only'] },
    { name: 'decrypt_blob_key_for_passkey()', desc: '解密服务端存储的 blob key（passkey-only 登录后返回给客户端）',   usedBy: ['passkey.passkey_login_verify'] },
  ],
  keyConstants: {
    TOTP_VALID_WINDOW: 1,
    BCRYPT_ROUNDS: '默认 12',
    JWT_ALGORITHM: 'HS256',
    PBKDF2_ITERATIONS: 100_000,
    PBKDF2_HASH: 'sha256',
    AES_MODE: 'GCM (12-byte nonce)',
    KEY_DERIVE_SALT_PREFIX: '"user-{user_id}"',
  },
};

// ─── ssh_verify.py ────────────────────────────────────────────────────────
export const SSH_VERIFY = {
  file: 'backend/app/ssh_verify.py',
  purpose: 'SSH 公钥解析与 challenge-response 签名验证',
  supportedKeys: ['ssh-ed25519', 'ssh-rsa'],
  functions: [
    { name: 'parse_ssh_public_key(content)',                     desc: 'cryptography load_ssh_public_key → PublicKeyTypes 或 None' },
    { name: 'compute_fingerprint(content)',                      desc: 'SHA256 指纹 "SHA256:<base64>"' },
    { name: 'verify_ssh_signature(key_content, challenge, sig)', desc: 'Ed25519.verify 或 RSA-PKCS1v15-SHA256.verify → bool' },
  ],
};
