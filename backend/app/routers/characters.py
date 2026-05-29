from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.deps import get_current_user
from app.database import get_db
import aiosqlite

router = APIRouter()


class CharacterCreateRequest(BaseModel):
    name: str
    card_text: str
    model: str = ""
    temperature: float = 0.7
    avatar_url: str = ""


class CharacterUpdateRequest(BaseModel):
    name: Optional[str] = None
    card_text: Optional[str] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    avatar_url: Optional[str] = None


@router.get("")
async def list_characters(user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        "SELECT id, name, model, temperature, avatar_url, created_at, updated_at FROM characters WHERE user_id = ? ORDER BY updated_at DESC",
        (user["id"],),
    )
    return [dict(r) for r in rows]


@router.post("")
async def create_character(req: CharacterCreateRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    cursor = await db.execute(
        "INSERT INTO characters (user_id, name, card_text, model, temperature, avatar_url) VALUES (?, ?, ?, ?, ?, ?)",
        (user["id"], req.name, req.card_text, req.model, req.temperature, req.avatar_url),
    )
    await db.commit()
    return {"id": cursor.lastrowid}


@router.get("/{char_id}")
async def get_character(char_id: int, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT * FROM characters WHERE id = ? AND user_id = ?", (char_id, user["id"]))
    if not rows:
        raise HTTPException(404, "Character not found")
    return dict(rows[0])


@router.put("/{char_id}")
async def update_character(char_id: int, req: CharacterUpdateRequest, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id FROM characters WHERE id = ? AND user_id = ?", (char_id, user["id"]))
    if not rows:
        raise HTTPException(404, "Character not found")
    if req.name is not None:
        await db.execute("UPDATE characters SET name = ? WHERE id = ?", (req.name, char_id))
    if req.card_text is not None:
        await db.execute("UPDATE characters SET card_text = ? WHERE id = ?", (req.card_text, char_id))
    if req.model is not None:
        await db.execute("UPDATE characters SET model = ? WHERE id = ?", (req.model, char_id))
    if req.temperature is not None:
        await db.execute("UPDATE characters SET temperature = ? WHERE id = ?", (req.temperature, char_id))
    if req.avatar_url is not None:
        await db.execute("UPDATE characters SET avatar_url = ? WHERE id = ?", (req.avatar_url, char_id))
    await db.execute("UPDATE characters SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", (char_id,))
    await db.commit()
    return {"ok": True}


@router.delete("/{char_id}")
async def delete_character(char_id: int, user: dict = Depends(get_current_user), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id FROM characters WHERE id = ? AND user_id = ?", (char_id, user["id"]))
    if not rows:
        raise HTTPException(404, "Character not found")
    await db.execute("DELETE FROM characters WHERE id = ?", (char_id,))
    await db.commit()
    return {"ok": True}
