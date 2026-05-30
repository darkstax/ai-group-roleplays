"""Tests for SSH key parsing and signature verification."""
import pytest
import base64
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15

from app.ssh_verify import parse_ssh_public_key, compute_fingerprint, verify_ssh_signature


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
