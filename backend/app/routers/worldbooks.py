from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.deps import get_current_user
from app.database import get_db
import json
import aiosqlite

router = APIRouter()


class WorldBookCreateRequest(BaseModel):
    name: str
    description: str = ""
    entries: list = []


class WorldBookUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    entries: Optional[list] = None


@router.get("")
async def list_worldbooks(user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        "SELECT id, name, description, created_at, updated_at FROM world_books WHERE user_id = ? ORDER BY updated_at DESC",
        (user["id"],),
    )
    return [dict(r) for r in rows]


@router.post("")
async def create_worldbook(req: WorldBookCreateRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    cursor = await db.execute(
        "INSERT INTO world_books (user_id, name, description, entries_json) VALUES (?, ?, ?, ?)",
        (user["id"], req.name, req.description, json.dumps(req.entries, ensure_ascii=False)),
    )
    await db.commit()
    return {"id": cursor.lastrowid}


@router.get("/{wb_id}")
async def get_worldbook(wb_id: int, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT * FROM world_books WHERE id = ? AND user_id = ?", (wb_id, user["id"]))
    if not rows:
        raise HTTPException(404, "World book not found")
    row = dict(rows[0])
    row["entries"] = json.loads(row.pop("entries_json", "[]"))
    return row


@router.put("/{wb_id}")
async def update_worldbook(wb_id: int, req: WorldBookUpdateRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id FROM world_books WHERE id = ? AND user_id = ?", (wb_id, user["id"]))
    if not rows:
        raise HTTPException(404, "World book not found")
    if req.name is not None:
        await db.execute("UPDATE world_books SET name = ? WHERE id = ?", (req.name, wb_id))
    if req.description is not None:
        await db.execute("UPDATE world_books SET description = ? WHERE id = ?", (req.description, wb_id))
    if req.entries is not None:
        await db.execute("UPDATE world_books SET entries_json = ? WHERE id = ?", (json.dumps(req.entries, ensure_ascii=False), wb_id))
    await db.execute("UPDATE world_books SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", (wb_id,))
    await db.commit()
    return {"ok": True}


@router.delete("/{wb_id}")
async def delete_worldbook(wb_id: int, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id FROM world_books WHERE id = ? AND user_id = ?", (wb_id, user["id"]))
    if not rows:
        raise HTTPException(404, "World book not found")
    await db.execute("DELETE FROM world_books WHERE id = ?", (wb_id,))
    await db.commit()
    return {"ok": True}


@router.post("/import")
async def import_worldbook(req: WorldBookCreateRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    """Import a Quill-format world book."""
    cursor = await db.execute(
        "INSERT INTO world_books (user_id, name, description, entries_json) VALUES (?, ?, ?, ?)",
        (user["id"], req.name, req.description, json.dumps(req.entries, ensure_ascii=False)),
    )
    await db.commit()
    return {"id": cursor.lastrowid}
