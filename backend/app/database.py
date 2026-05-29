import aiosqlite
from app.config import settings
from pathlib import Path

_db: aiosqlite.Connection | None = None


async def get_db() -> aiosqlite.Connection:
    global _db
    if _db is None:
        Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
        _db = await aiosqlite.connect(settings.database_path)
        _db.row_factory = aiosqlite.Row
        await _db.execute("PRAGMA journal_mode=WAL")
        await _db.execute("PRAGMA foreign_keys=ON")
    return _db


async def init_db():
    db = await get_db()
    schema_path = Path(__file__).parent / "schema.sql"
    await db.executescript(schema_path.read_text(encoding="utf-8"))
    await db.commit()


async def close_db():
    global _db
    if _db:
        await _db.close()
        _db = None
