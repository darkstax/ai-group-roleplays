import json
import asyncio
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from app.deps import get_current_user
from app.database import get_db
from app.services.relay_engine import execute_relay
import aiosqlite

router = APIRouter()


@router.post("/{room_id}/relay")
async def relay(
    room_id: int,
    request: Request,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    # Verify room ownership
    rooms = await db.execute_fetchall("SELECT * FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"]))
    if not rooms:
        raise HTTPException(404, "Room not found")

    # Get API key from header
    api_key = request.headers.get("X-Api-Key")
    if not api_key:
        raise HTTPException(400, "X-Api-Key header required")

    # Parse body: decrypted config + history
    body = await request.json()
    room_config = body.get("config")
    if not room_config:
        raise HTTPException(400, "Decrypted config required in body")

    # Get provider base URL
    provider_id = body.get("provider_id", "deepseek")
    custom_base_url = body.get("base_url")

    if custom_base_url:
        base_url = custom_base_url
    else:
        from app.config import settings
        with open(settings.providers_config, "r", encoding="utf-8") as f:
            providers = json.load(f)["providers"]
        provider = next((p for p in providers if p["id"] == provider_id), None)
        if not provider:
            raise HTTPException(400, f"Provider {provider_id} not found")
        base_url = provider["base_url"]

    history = body.get("history", [])

    async def event_stream():
        queue = asyncio.Queue()
        current_event = ""

        async def on_token(data):
            await queue.put(("token", data))

        async def on_turn_done(data):
            await queue.put(("turn_done", data))

        async def on_error(data):
            await queue.put(("error", data))

        async def run_relay():
            new_msgs = await execute_relay(
                room_config, history, api_key, base_url, on_token, on_turn_done, on_error,
            )
            await queue.put(("round_done", {"new_messages_count": len(new_msgs)}))

        task = asyncio.create_task(run_relay())

        while True:
            event_type, data = await queue.get()
            yield f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
            if event_type in ("round_done", "error"):
                break

    return StreamingResponse(event_stream(), media_type="text/event-stream")
