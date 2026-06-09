import aiosqlite
from app.config import settings
from pathlib import Path
import logging

logger = logging.getLogger("uvicorn.error")

_db: aiosqlite.Connection | None = None


async def _ensure_db() -> aiosqlite.Connection:
    """Return the shared DB connection, creating it on first call."""
    global _db
    if _db is None:
        Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
        _db = await aiosqlite.connect(settings.database_path)
        _db.row_factory = aiosqlite.Row
        await _db.execute("PRAGMA journal_mode=WAL")
        await _db.execute("PRAGMA foreign_keys=ON")
    return _db


async def get_db():
    """FastAPI dependency — yields shared DB connection; auto-rollback on error."""
    db = await _ensure_db()
    try:
        yield db
    except Exception:
        try:
            await db.rollback()
        except Exception:
            pass
        raise


async def init_db():
    db = await _ensure_db()
    schema_path = Path(__file__).parent / "schema.sql"
    await db.executescript(schema_path.read_text(encoding="utf-8"))
    # Migrate: add missing columns
    await _migrate_columns(db)
    await db.commit()


async def _migrate_columns(db: aiosqlite.Connection):
    """Add columns that were added after the table was first created."""
    migrations = [
        ("characters", "model", "TEXT DEFAULT ''"),
        ("characters", "temperature", "REAL DEFAULT 0.7"),
        ("characters", "avatar_url", "TEXT DEFAULT ''"),
        ("users", "passkey_only_enabled", "INTEGER DEFAULT 0"),
        ("users", "passkey_encrypted_blob_key", "TEXT DEFAULT ''"),
        ("users", "ssh_public_keys", "TEXT DEFAULT '[]'"),
    ]
    for table, column, col_type in migrations:
        try:
            await db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
            logger.info("Migration: added %s.%s", table, column)
        except Exception as e:
            if "duplicate column" in str(e).lower():
                pass  # Column already exists
            else:
                logger.warning("Migration failed for %s.%s: %s", table, column, e)


async def get_db_connection() -> aiosqlite.Connection:
    """Get a direct database connection (for use outside FastAPI dependency injection)."""
    db = await aiosqlite.connect(settings.database_path)
    db.row_factory = aiosqlite.Row
    return db


async def close_db():
    global _db
    if _db:
        await _db.close()
        _db = None
