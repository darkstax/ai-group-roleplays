"""Provider listing and model auto-discovery."""
import copy
import ipaddress
import json
import logging
import os
import socket
from pathlib import Path
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException
from app.config import settings
from app.deps import get_current_user
from app.models import ModelFetchRequest
from app.services.providers_config import load_providers
import httpx

logger = logging.getLogger("uvicorn.error")
router = APIRouter()

# Model cache file path (plain JSON, no encryption needed)
# Store in data dir so it survives Docker rebuilds
_MODELS_CACHE_PATH = Path(settings.database_path).parent / "models_cache.json"


def _read_models_cache() -> dict[str, list[str]]:
    """Read cached models keyed by provider_id."""
    try:
        if _MODELS_CACHE_PATH.exists():
            data = json.loads(_MODELS_CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception as e:
        logger.warning("Failed to read models cache: %s", e)
    return {}


def _write_models_cache(cache: dict[str, list[str]]):
    """Persist models cache to disk."""
    try:
        _MODELS_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        _MODELS_CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        logger.warning("Failed to write models cache: %s", e)


def _load_providers():
    data = copy.deepcopy(load_providers())
    # Merge cached models into provider definitions
    cache = _read_models_cache()
    for p in data.get("providers", []):
        cached = cache.get(p["id"], [])
        if cached:
            # Merge: keep cached models + any manually added ones (union, preserve order)
            merged = list(dict.fromkeys(cached + (p.get("models") or [])))
            p["models"] = merged
    return data


def _validate_public_models_url(base_url: str) -> str:
    """Allow only public http(s) provider endpoints for /models discovery."""
    parsed = urlparse(base_url)
    if parsed.scheme not in ("http", "https"):
        raise HTTPException(400, "Invalid base_url scheme")

    hostname = parsed.hostname
    if not hostname:
        raise HTTPException(400, "Invalid base_url: missing hostname")
    if hostname.lower() == "localhost":
        raise HTTPException(400, "Requests to internal/private addresses are not allowed")

    try:
        addrinfo = socket.getaddrinfo(hostname, parsed.port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise HTTPException(400, f"Cannot resolve hostname: {hostname}")

    for _, _, _, _, sockaddr in addrinfo:
        ip = ipaddress.ip_address(sockaddr[0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise HTTPException(400, "Requests to internal/private addresses are not allowed")

    return base_url.rstrip("/")


@router.get("")
async def list_providers():
    return _load_providers()


@router.post("/models")
async def fetch_models(req: ModelFetchRequest, _user: dict = Depends(get_current_user)):
    """Proxy GET /models to provider API. Returns filtered chat model IDs.
    Also caches results for the matched provider_id if provided.
    """
    base_url = _validate_public_models_url(req.base_url)
    models_url = f"{base_url}/models"

    headers = {
        "Authorization": f"Bearer {req.api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(models_url, headers=headers)
    except httpx.TimeoutException:
        raise HTTPException(502, "Provider /models request timed out")
    except httpx.RequestError as e:
        raise HTTPException(502, f"Cannot reach provider: {e}")

    if resp.status_code != 200:
        raise HTTPException(
            resp.status_code if resp.status_code < 500 else 502,
            f"Provider returned {resp.status_code}: {resp.text[:200]}"
        )

    try:
        data = resp.json()
    except Exception:
        raise HTTPException(502, "Provider returned non-JSON response")

    raw_models = data.get("data", data.get("models", []))
    if isinstance(raw_models, list):
        if raw_models and isinstance(raw_models[0], dict):
            all_ids = [m.get("id", "") for m in raw_models]
        else:
            all_ids = [str(m) for m in raw_models]
    else:
        all_ids = []

    SKIP_PREFIXES = (
        "text-embedding", "text-moderation", "whisper-", "tts-",
        "dall-e", "davinci", "babbage", "text-similarity",
    )
    SKIP_CONTAINS = ("embedding", "moderation", "audio", "whisper", "tts", "dall-e", "transcription")

    chat_models = []
    for mid in all_ids:
        if not mid:
            continue
        lower = mid.lower()
        if lower.startswith(SKIP_PREFIXES):
            continue
        if any(kw in lower for kw in SKIP_CONTAINS):
            continue
        chat_models.append(mid)

    logger.info("Model fetch from %s: %d total -> %d chat models", base_url, len(all_ids), len(chat_models))

    # Auto-cache: find matching provider_id from the base_url config
    provider_id = getattr(req, "provider_id", None) or ""
    if not provider_id:
        try:
            for p in load_providers().get("providers", []):
                if p["base_url"].rstrip("/") == base_url:
                    provider_id = p["id"]
                    break
        except Exception:
            pass

    if provider_id and chat_models:
        cache = _read_models_cache()
        # Merge: union with existing cache
        existing = cache.get(provider_id, [])
        merged = list(dict.fromkeys(chat_models + existing))
        cache[provider_id] = merged
        _write_models_cache(cache)
        logger.info("Cached %d models for provider '%s'", len(merged), provider_id)

    return {"models": chat_models, "cached_provider_id": provider_id if provider_id else None}
