"""Provider listing and model auto-discovery."""
import json
import logging
from fastapi import APIRouter, HTTPException
from app.config import settings
from app.models import ModelFetchRequest
import httpx

logger = logging.getLogger("uvicorn.error")
router = APIRouter()


@router.get("")
async def list_providers():
    with open(settings.providers_config, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


@router.post("/models")
async def fetch_models(req: ModelFetchRequest):
    """Proxy GET /models to provider API. Returns filtered chat model IDs."""
    base_url = req.base_url.rstrip("/")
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
    return {"models": chat_models}
