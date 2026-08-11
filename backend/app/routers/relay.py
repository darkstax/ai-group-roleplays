import json
import re
import asyncio
import ipaddress
import logging
import socket
from urllib.parse import urlparse
from typing import Optional
from app.services.relay_engine import execute_relay
from app.services.worldbook_matcher import get_constant_entries, match_entries
from app.deps import get_current_user
from app.database import get_db
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
import aiosqlite

router = APIRouter()
logger = logging.getLogger(__name__)


def _check_ssrf(url: str) -> None:
    """Block requests to private/loopback/link-local addresses (SSRF protection)."""
    parsed = urlparse(url)
    hostname = parsed.hostname
    if not hostname:
        raise HTTPException(400, "Invalid base_url: missing hostname")
    try:
        resolved = socket.gethostbyname(hostname)
        ip = ipaddress.ip_address(resolved)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast:
            raise HTTPException(400, "Requests to internal/private addresses are not allowed")
    except socket.gaierror:
        raise HTTPException(400, f"Cannot resolve hostname: {hostname}")


def parse_mention(text: str, character_names: list[str]) -> Optional[str]:
    """Check if user message @mentions a specific character. Returns name or None."""
    for name in character_names:
        if re.search(rf"@{re.escape(name)}\b", text):
            return name
    return None


@router.post("/{room_id}/relay")
async def relay(
    room_id: int,
    request: Request,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    rooms = await db.execute_fetchall("SELECT * FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"]))
    if not rooms:
        raise HTTPException(404, "Room not found")

    api_key = request.headers.get("X-Api-Key")
    if not api_key:
        raise HTTPException(400, "X-Api-Key header required")

    body = await request.json()
    room_config = body.get("config")
    if not room_config:
        raise HTTPException(400, "Decrypted config required in body")

    provider_id = body.get("provider_id", "deepseek")
    custom_base_url = body.get("base_url")

    if custom_base_url:
        # SSRF protection: validate scheme AND block internal addresses
        parsed = urlparse(custom_base_url)
        if parsed.scheme not in ("http", "https"):
            raise HTTPException(400, "Invalid base_url scheme")
        _check_ssrf(custom_base_url)
        base_url = custom_base_url
    else:
        from app.services.providers_config import load_providers
        provider = next(
            (p for p in load_providers().get("providers", []) if p["id"] == provider_id),
            None,
        )
        if not provider:
            raise HTTPException(400, f"Provider {provider_id} not found")
        base_url = provider["base_url"]

    history = body.get("history", [])

    # Load character cards with model/temperature
    character_cards = {}
    character_ids = room_config.get("character_ids", [])
    if not character_ids and room_config.get("character_id"):
        character_ids = [room_config["character_id"]]

    for cid in character_ids:
        chars = await db.execute_fetchall(
            """
            SELECT c.id, c.name, COALESCE(b.content_text, c.card_text) AS card_text,
                   c.model, c.temperature, c.avatar_url
            FROM characters c
            LEFT JOIN content_blobs b ON b.id = c.blob_id
            WHERE c.id = ? AND c.user_id = ? AND c.allow_relay = 1
            """,
            (cid, user["id"])
        )
        if chars:
            c = chars[0]
            character_cards[str(c["id"])] = {
                "id": str(c["id"]),
                "name": c["name"],
                "card_text": c["card_text"],
                "model": c["model"] or "",
                "temperature": c["temperature"] or 0.7,
                "avatar_url": c["avatar_url"] or "",
            }

    # Load world book entries
    world_book_entries = []
    for wb_id in room_config.get("world_book_ids", []):
        wbs = await db.execute_fetchall(
            """
            SELECT COALESCE(b.content_text, w.entries_json) AS entries_json
            FROM world_books w
            LEFT JOIN content_blobs b ON b.id = w.blob_id
            WHERE w.id = ? AND w.user_id = ? AND w.allow_relay = 1
            """,
            (wb_id, user["id"]),
        )
        if wbs:
            entries = json.loads(wbs[0]["entries_json"])
            world_book_entries.extend(entries)

    user_text = " ".join(m.get("content", "") for m in history if m.get("role") == "user")
    matched_wb = match_entries(world_book_entries, user_text, top_k=4)
    constant_wb = get_constant_entries(world_book_entries)

    enhanced_config = {**room_config}
    enhanced_config["character_cards"] = character_cards
    enhanced_config["matched_worldbook"] = [
        {"title": e.get("title", ""), "content": e.get("content", "")}
        for e in constant_wb + matched_wb
    ]

    # @mention: override relay_order to only the mentioned character
    all_names = [c["name"] for c in character_cards.values()]
    last_user_msg = next((m["content"] for m in reversed(history) if m.get("role") == "user"), "")
    mentioned = parse_mention(last_user_msg, all_names)
    if mentioned:
        for cid, cdata in character_cards.items():
            if cdata["name"] == mentioned:
                enhanced_config["relay_order"] = [cid]
                break

    # Thinking mode config from room
    enhanced_config["thinking"] = room_config.get("thinking", False)
    enhanced_config["thinking_budget"] = room_config.get("thinking_budget", 4096)

    async def event_stream():
        queue = asyncio.Queue()
        relay_failed = False

        async def on_token(data):
            await queue.put(("token", data))

        async def on_turn_done(data):
            await queue.put(("turn_done", data))

        async def on_error(data):
            nonlocal relay_failed
            relay_failed = True
            await queue.put(("error", data))

        async def run_relay():
            try:
                new_msgs = await execute_relay(
                    enhanced_config, history, api_key, base_url, on_token, on_turn_done, on_error,
                )
                if not relay_failed:
                    await queue.put(("round_done", {"new_messages_count": len(new_msgs)}))
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Unexpected relay failure for room_id=%s", room_id)
                await on_error({"speaker": "系统", "error": "接力服务异常，请稍后重试"})

        task = asyncio.create_task(run_relay())

        try:
            while True:
                event_type, data = await queue.get()
                yield f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
                if event_type in ("round_done", "error"):
                    break
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.delete("/{room_id}/messages/{message_id}")
async def delete_message_from(room_id: int, message_id: int, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    """Delete a message and all messages after it in the same room."""
    rooms = await db.execute_fetchall("SELECT id FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"]))
    if not rooms:
        raise HTTPException(404, "Room not found")

    # Find the target message's created_at timestamp
    msgs = await db.execute_fetchall(
        "SELECT created_at FROM messages WHERE id = ? AND room_id = ?",
        (message_id, room_id)
    )
    if not msgs:
        raise HTTPException(404, "Message not found")

    target_time = msgs[0]["created_at"]

    # Delete this message and all later ones by id
    await db.execute(
        "DELETE FROM messages WHERE room_id = ? AND id >= ?",
        (room_id, message_id)
    )
    await db.commit()
    return {"ok": True}
