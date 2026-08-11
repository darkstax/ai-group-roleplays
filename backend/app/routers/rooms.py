from fastapi import APIRouter, Depends, HTTPException
from app.deps import get_current_user
from app.models import RoomCreateRequest, RoomUpdateRequest, MessageCreateRequest, MessageUpdateRequest
from app.database import get_db
import aiosqlite

router = APIRouter()


@router.get("")
async def list_rooms(user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        "SELECT id, name, created_at, updated_at FROM rooms WHERE user_id = ? ORDER BY updated_at DESC",
        (user["id"],),
    )
    return [dict(r) for r in rows]


@router.post("")
async def create_room(req: RoomCreateRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    cursor = await db.execute(
        "INSERT INTO rooms (user_id, name, encrypted_config, config_iv) VALUES (?, ?, ?, ?)",
        (user["id"], req.name, req.encrypted_config, req.config_iv),
    )
    await db.commit()
    return {"id": cursor.lastrowid}


@router.get("/{room_id}")
async def get_room(room_id: int, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        "SELECT * FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"])
    )
    if not rows:
        raise HTTPException(404, "Room not found")
    return dict(rows[0])


@router.put("/{room_id}")
async def update_room(room_id: int, req: RoomUpdateRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"]))
    if not rows:
        raise HTTPException(404, "Room not found")
    if req.name:
        await db.execute("UPDATE rooms SET name = ? WHERE id = ?", (req.name, room_id))
    if req.encrypted_config:
        await db.execute("UPDATE rooms SET encrypted_config = ?, config_iv = ? WHERE id = ?", (req.encrypted_config, req.config_iv, room_id))
    await db.execute("UPDATE rooms SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", (room_id,))
    await db.commit()
    return {"ok": True}


@router.delete("/{room_id}")
async def delete_room(room_id: int, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"]))
    if not rows:
        raise HTTPException(404, "Room not found")
    await db.execute("DELETE FROM messages WHERE room_id = ?", (room_id,))
    await db.execute("DELETE FROM rooms WHERE id = ?", (room_id,))
    await db.commit()
    return {"ok": True}


@router.get("/{room_id}/messages")
async def list_messages(room_id: int, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"]))
    if not rows:
        raise HTTPException(404, "Room not found")
    msgs = await db.execute_fetchall(
        "SELECT * FROM messages WHERE room_id = ? ORDER BY created_at ASC", (room_id,)
    )
    return [dict(m) for m in msgs]


@router.post("/{room_id}/messages")
async def create_message(room_id: int, req: MessageCreateRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id FROM rooms WHERE id = ? AND user_id = ?", (room_id, user["id"]))
    if not rows:
        raise HTTPException(404, "Room not found")
    cursor = await db.execute(
        "INSERT INTO messages (room_id, role, speaker, content, iv) VALUES (?, ?, ?, ?, ?)",
        (room_id, req.role, req.speaker, req.content, req.iv),
    )
    await db.commit()
    return {"id": cursor.lastrowid}


@router.put("/{room_id}/messages/{message_id}")
async def update_message(
    room_id: int,
    message_id: int,
    req: MessageUpdateRequest,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    rows = await db.execute_fetchall(
        """
        SELECT m.id
        FROM messages m
        JOIN rooms r ON r.id = m.room_id
        WHERE m.id = ? AND m.room_id = ? AND r.user_id = ?
        """,
        (message_id, room_id, user["id"]),
    )
    if not rows:
        raise HTTPException(404, "Message not found")
    await db.execute(
        "UPDATE messages SET content = ?, iv = ? WHERE id = ?",
        (req.content, req.iv, message_id),
    )
    await db.execute(
        "UPDATE rooms SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (room_id,),
    )
    await db.commit()
    return {"ok": True}
