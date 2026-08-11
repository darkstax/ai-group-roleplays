import aiosqlite
import pytest

from app.database import _migrate_columns


@pytest.mark.asyncio
async def test_auth_version_is_added_to_existing_users_table(tmp_path):
    db = await aiosqlite.connect(tmp_path / "legacy.db")
    db.row_factory = aiosqlite.Row
    try:
        await db.executescript(
            """
            CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT);
            CREATE TABLE characters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                card_text TEXT
            );
            CREATE TABLE world_books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entries_json TEXT
            );
            """
        )

        await _migrate_columns(db)
        await db.execute("INSERT INTO users DEFAULT VALUES")
        await db.commit()

        columns = await db.execute_fetchall("PRAGMA table_info(users)")
        auth_version = next(row for row in columns if row["name"] == "auth_version")
        assert auth_version["notnull"] == 1
        assert auth_version["dflt_value"] == "1"
        user = (await db.execute_fetchall("SELECT auth_version FROM users"))[0]
        assert user["auth_version"] == 1
    finally:
        await db.close()
