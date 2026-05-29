from fastapi import APIRouter
from app.config import settings
import json

router = APIRouter()


@router.get("")
async def list_providers():
    with open(settings.providers_config, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data
