import hashlib
import json

import aiosqlite


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


async def get_or_create_blob(db: aiosqlite.Connection, kind: str, content: str) -> int:
    content_hash = hash_text(content)
    rows = await db.execute_fetchall(
        "SELECT id FROM content_blobs WHERE kind = ? AND content_hash = ?",
        (kind, content_hash),
    )
    if rows:
        blob_id = int(rows[0]["id"])
        await db.execute("UPDATE content_blobs SET ref_count = ref_count + 1 WHERE id = ?", (blob_id,))
        return blob_id

    cursor = await db.execute(
        """
        INSERT INTO content_blobs (kind, content_hash, content_text, size_bytes, ref_count)
        VALUES (?, ?, ?, ?, 1)
        """,
        (kind, content_hash, content, len(content.encode("utf-8"))),
    )
    return int(cursor.lastrowid)


async def replace_blob_ref(db: aiosqlite.Connection, old_blob_id: int | None, kind: str, content: str) -> int:
    new_blob_id = await get_or_create_blob(db, kind, content)
    if old_blob_id and old_blob_id != new_blob_id:
        await decrement_blob_ref(db, old_blob_id)
    return new_blob_id


async def decrement_blob_ref(db: aiosqlite.Connection, blob_id: int | None) -> None:
    if not blob_id:
        return
    await db.execute(
        "UPDATE content_blobs SET ref_count = MAX(ref_count - 1, 0) WHERE id = ?",
        (blob_id,),
    )
