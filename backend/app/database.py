import aiosqlite
from app.config import settings
from pathlib import Path
import logging
import json
from app.services.content_blobs import canonical_json, get_or_create_blob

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
    await db.execute(
        """
        CREATE TABLE IF NOT EXISTS refresh_tokens (
            jti TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            family_id TEXT NOT NULL,
            token_version INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'active',
            expires_at TIMESTAMP NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            rotated_at TIMESTAMP,
            revoked_at TIMESTAMP,
            last_used_at TIMESTAMP,
            replaced_by_jti TEXT,
            revocation_reason TEXT
        )
        """
    )
    await db.execute("CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user_id ON refresh_tokens(user_id)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_refresh_tokens_family_id ON refresh_tokens(family_id)")
    await db.execute(
        """
        CREATE TABLE IF NOT EXISTS content_blobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            content_text TEXT NOT NULL,
            size_bytes INTEGER NOT NULL DEFAULT 0,
            ref_count INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(kind, content_hash)
        )
        """
    )

    migrations = [
        ("characters", "model", "TEXT DEFAULT ''"),
        ("characters", "temperature", "REAL DEFAULT 0.7"),
        ("characters", "avatar_url", "TEXT DEFAULT ''"),
        ("characters", "allow_relay", "INTEGER DEFAULT 0"),
        ("characters", "blob_id", "INTEGER REFERENCES content_blobs(id)"),
        ("world_books", "allow_relay", "INTEGER DEFAULT 0"),
        ("world_books", "blob_id", "INTEGER REFERENCES content_blobs(id)"),
        ("users", "passkey_only_enabled", "INTEGER DEFAULT 0"),
        ("users", "passkey_encrypted_blob_key", "TEXT DEFAULT ''"),
        ("users", "ssh_public_keys", "TEXT DEFAULT '[]'"),
        ("users", "auth_version", "INTEGER NOT NULL DEFAULT 1"),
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
    await db.execute("CREATE INDEX IF NOT EXISTS idx_characters_blob_id ON characters(blob_id)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_world_books_blob_id ON world_books(blob_id)")
    await _migrate_library_blobs(db)


async def _migrate_library_blobs(db: aiosqlite.Connection):
    characters = await db.execute_fetchall(
        "SELECT id, card_text FROM characters WHERE blob_id IS NULL AND card_text IS NOT NULL"
    )
    for row in characters:
        blob_id = await get_or_create_blob(db, "character_card", row["card_text"])
        await db.execute("UPDATE characters SET blob_id = ? WHERE id = ?", (blob_id, row["id"]))

    world_books = await db.execute_fetchall(
        "SELECT id, entries_json FROM world_books WHERE blob_id IS NULL AND entries_json IS NOT NULL"
    )
    for row in world_books:
        try:
            content = canonical_json(json.loads(row["entries_json"] or "[]"))
        except Exception:
            content = row["entries_json"] or "[]"
        blob_id = await get_or_create_blob(db, "world_book_entries", content)
        await db.execute("UPDATE world_books SET blob_id = ? WHERE id = ?", (blob_id, row["id"]))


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
