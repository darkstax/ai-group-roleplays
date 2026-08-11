"""Tests for SSH key parsing and signature verification."""
import pytest
import base64
import hashlib
import shutil
import struct
import subprocess
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15

from app.ssh_verify import parse_ssh_public_key, compute_fingerprint, verify_ssh_signature


def _ssh_string(value: bytes) -> bytes:
    return struct.pack(">I", len(value)) + value


def _sshsig_ed25519(
    private_key: Ed25519PrivateKey,
    challenge: bytes,
    namespace: bytes = b"api",
) -> bytes:
    hash_name = b"sha512"
    signed_data = b"".join(
        [
            b"SSHSIG",
            _ssh_string(namespace),
            _ssh_string(b""),
            _ssh_string(hash_name),
            _ssh_string(hashlib.sha512(challenge).digest()),
        ]
    )
    signature_blob = _ssh_string(b"ssh-ed25519") + _ssh_string(
        private_key.sign(signed_data)
    )
    return b"".join(
        [
            b"SSHSIG",
            struct.pack(">I", 1),
            _ssh_string(b"embedded-key-not-trusted"),
            _ssh_string(namespace),
            _ssh_string(b""),
            _ssh_string(hash_name),
            _ssh_string(signature_blob),
        ]
    )


class TestParseSSHPublicKey:
    def test_parse_ed25519(self):
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        ssh_bytes = public_key.public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
        parsed = parse_ssh_public_key(ssh_bytes.decode())
        assert parsed is not None
        assert isinstance(parsed, Ed25519PublicKey)

    def test_parse_rsa_2048(self):
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public_key = private_key.public_key()
        ssh_bytes = public_key.public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
        parsed = parse_ssh_public_key(ssh_bytes.decode())
        assert parsed is not None
        assert isinstance(parsed, RSAPublicKey)
        assert parsed.key_size == 2048

    def test_parse_invalid_returns_none(self):
        assert parse_ssh_public_key("not-a-valid-key") is None
        assert parse_ssh_public_key("") is None


class TestFingerprint:
    def test_fingerprint_format(self):
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        ssh_bytes = public_key.public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
        fp = compute_fingerprint(ssh_bytes.decode())
        assert fp.startswith("SHA256:")
        assert len(fp) > 10


class TestVerifySignature:
    def test_ed25519_valid_signature(self):
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        ssh_bytes = public_key.public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
        challenge = b"test challenge nonce 32 bytes!!!!"
        signature = private_key.sign(challenge)
        assert verify_ssh_signature(ssh_bytes.decode(), challenge, signature) is True

    def test_ed25519_invalid_signature(self):
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        ssh_bytes = public_key.public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
        challenge = b"test challenge nonce 32 bytes!!!!"
        bad_signature = b"\x00" * 64
        assert verify_ssh_signature(ssh_bytes.decode(), challenge, bad_signature) is False

    def test_rsa_signature(self):
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public_key = private_key.public_key()
        ssh_bytes = public_key.public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
        challenge = b"test challenge nonce 32 bytes!!!!"
        signature = private_key.sign(challenge, PKCS1v15(), hashes.SHA256())
        assert verify_ssh_signature(ssh_bytes.decode(), challenge, signature) is True

    def test_none_key_returns_false(self):
        assert verify_ssh_signature("", b"challenge", b"sig") is False

    def test_openssh_sshsig_wrapper(self):
        private_key = Ed25519PrivateKey.generate()
        ssh_bytes = private_key.public_key().public_bytes(
            serialization.Encoding.OpenSSH,
            serialization.PublicFormat.OpenSSH,
        )
        challenge = b"test challenge nonce 32 bytes!!!!"

        assert verify_ssh_signature(
            ssh_bytes.decode(),
            challenge,
            _sshsig_ed25519(private_key, challenge),
        ) is True

    def test_openssh_sshsig_rejects_wrong_namespace(self):
        private_key = Ed25519PrivateKey.generate()
        ssh_bytes = private_key.public_key().public_bytes(
            serialization.Encoding.OpenSSH,
            serialization.PublicFormat.OpenSSH,
        )
        challenge = b"test challenge nonce 32 bytes!!!!"

        assert verify_ssh_signature(
            ssh_bytes.decode(),
            challenge,
            _sshsig_ed25519(private_key, challenge, namespace=b"file"),
        ) is False

    @pytest.mark.skipif(shutil.which("ssh-keygen") is None, reason="ssh-keygen unavailable")
    def test_real_ssh_keygen_signature_wrapper(self, tmp_path):
        key_path = tmp_path / "deploy_key"
        challenge_path = tmp_path / "challenge.bin"
        challenge = b"real openssh challenge payload"
        challenge_path.write_bytes(challenge)
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key_path)],
            check=True,
        )
        subprocess.run(
            ["ssh-keygen", "-Y", "sign", "-f", str(key_path), "-n", "api", str(challenge_path)],
            check=True,
            capture_output=True,
        )

        armored_signature = challenge_path.with_suffix(".bin.sig").read_text(
            encoding="ascii"
        )
        encoded_signature = "".join(
            line
            for line in armored_signature.splitlines()
            if not line.startswith("-----")
        )

        assert verify_ssh_signature(
            key_path.with_suffix(".pub").read_text(encoding="utf-8"),
            challenge,
            base64.b64decode(encoded_signature),
        ) is True
