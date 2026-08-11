"""SSH public key parsing and signature verification utilities."""
import base64
import hashlib
import logging
import struct
from typing import Optional

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from cryptography.hazmat.primitives.asymmetric.types import PublicKeyTypes
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.serialization import load_ssh_public_key

logger = logging.getLogger("uvicorn.error")


def parse_ssh_public_key(key_content: str) -> Optional[PublicKeyTypes]:
    """Parse an SSH public key string. Returns key object or None."""
    if not key_content or not key_content.strip():
        return None
    try:
        key_content = key_content.strip()
        if not key_content.startswith(("ssh-ed25519", "ssh-rsa")):
            return None
        public_key = load_ssh_public_key(key_content.encode())
        return public_key
    except Exception as e:
        logger.warning("Failed to parse SSH public key: %s", e)
        return None


def compute_fingerprint(key_content: str) -> str:
    """SHA256 fingerprint. Returns 'SHA256:<base64>' format."""
    key_content = key_content.strip()
    parts = key_content.split()
    if len(parts) < 2:
        return ""
    raw = base64.b64decode(parts[1])
    digest = hashlib.sha256(raw).digest()
    b64 = base64.b64encode(digest).rstrip(b"=").decode()
    return f"SHA256:{b64}"


def verify_ssh_signature(key_content: str, challenge: bytes, signature: bytes) -> bool:
    """Verify a signature against an SSH public key. Returns True if valid."""
    public_key = parse_ssh_public_key(key_content)
    if public_key is None:
        return False
    try:
        if signature.startswith(b"SSHSIG"):
            return _verify_sshsig(public_key, challenge, signature)
        if isinstance(public_key, Ed25519PublicKey):
            public_key.verify(signature, challenge)
            return True
        elif isinstance(public_key, RSAPublicKey):
            public_key.verify(signature, challenge, PKCS1v15(), hashes.SHA256())
            return True
        else:
            logger.warning("Unsupported SSH key type: %s", type(public_key).__name__)
            return False
    except Exception as e:
        logger.debug("Signature verification failed: %s", e)
        return False


def _verify_sshsig(
    public_key: PublicKeyTypes,
    challenge: bytes,
    wrapper: bytes,
) -> bool:
    offset = len(b"SSHSIG")
    version, offset = _read_u32(wrapper, offset)
    if version != 1:
        return False

    _, offset = _read_ssh_string(wrapper, offset)
    namespace, offset = _read_ssh_string(wrapper, offset)
    reserved, offset = _read_ssh_string(wrapper, offset)
    hash_name_raw, offset = _read_ssh_string(wrapper, offset)
    signature_blob, offset = _read_ssh_string(wrapper, offset)
    if offset != len(wrapper) or namespace != b"api" or reserved:
        return False

    hash_name = hash_name_raw.decode("ascii")
    if hash_name not in {"sha256", "sha512"}:
        return False
    message_hash = hashlib.new(hash_name, challenge).digest()
    signed_data = b"".join(
        [
            b"SSHSIG",
            _ssh_string(namespace),
            _ssh_string(reserved),
            _ssh_string(hash_name_raw),
            _ssh_string(message_hash),
        ]
    )

    sig_algorithm_raw, sig_offset = _read_ssh_string(signature_blob, 0)
    raw_signature, sig_offset = _read_ssh_string(signature_blob, sig_offset)
    if sig_offset != len(signature_blob):
        return False
    sig_algorithm = sig_algorithm_raw.decode("ascii")

    if isinstance(public_key, Ed25519PublicKey):
        if sig_algorithm != "ssh-ed25519":
            return False
        public_key.verify(raw_signature, signed_data)
        return True
    if isinstance(public_key, RSAPublicKey):
        rsa_hashes = {
            "rsa-sha2-256": hashes.SHA256(),
            "rsa-sha2-512": hashes.SHA512(),
        }
        signature_hash = rsa_hashes.get(sig_algorithm)
        if signature_hash is None:
            return False
        public_key.verify(raw_signature, signed_data, PKCS1v15(), signature_hash)
        return True
    return False


def _read_u32(data: bytes, offset: int) -> tuple[int, int]:
    if offset + 4 > len(data):
        raise ValueError("Truncated SSHSIG integer")
    return struct.unpack_from(">I", data, offset)[0], offset + 4


def _read_ssh_string(data: bytes, offset: int) -> tuple[bytes, int]:
    length, offset = _read_u32(data, offset)
    end = offset + length
    if end > len(data):
        raise ValueError("Truncated SSHSIG string")
    return data[offset:end], end


def _ssh_string(value: bytes) -> bytes:
    return struct.pack(">I", len(value)) + value
