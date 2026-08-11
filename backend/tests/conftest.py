import pytest
import pytest_asyncio
import asyncio
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import get_db, init_db, close_db
import aiosqlite
from pathlib import Path


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def test_db(tmp_path):
    db_path = str(tmp_path / "test.db")
    db = await aiosqlite.connect(db_path)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA foreign_keys=ON")

    # Create tables
    schema_path = Path(__file__).parent.parent / "app" / "schema.sql"
    await db.executescript(schema_path.read_text(encoding="utf-8"))
    await db.commit()

    async def override_get_db():
        return db

    app.dependency_overrides[get_db] = override_get_db
    yield db
    await db.close()
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client(test_db):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
