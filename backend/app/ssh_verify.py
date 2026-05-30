"""SSH public key parsing and signature verification utilities."""
import base64
import hashlib
import logging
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
