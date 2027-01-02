import pytest
import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.dependencies import get_db
from app.core.config import settings
from app.main import app
from app.models import Base

BANK_ID=BANK_ID = "00000000-0000-0000-0000-000000000001"

@pytest.fixture()
async def engine():
    url=settings.test_database_url
    assert url and 'test' in url, "test_database_url must point at a test database"
    eng= create_async_engine(url,poolclass=NullPool)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text("""
            CREATE OR REPLACE FUNCTION prevent_ledger_mutation() RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'ledger_entries is append-only: % is not allowed', TG_OP;
            END;
            $$ LANGUAGE plpgsql
        """))
        await conn.execute(text('DROP TRIGGER IF EXISTS ledger_entries_append_only ON "LedgerEntry"'))
        await conn.execute(text("""
            CREATE TRIGGER ledger_entries_append_only
            BEFORE UPDATE OR DELETE ON "LedgerEntry"
            FOR EACH ROW EXECUTE FUNCTION prevent_ledger_mutation()
        """))
        tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
        await conn.execute(
            text(
                "INSERT INTO accounts (id, user_id, type, currency, cached_balance, code) "
                "VALUES (CAST(:id AS uuid), NULL, 'SYSTEM', 'INR', 0, 'BANK')"
            ),
            {"id": BANK_ID},
        )
    yield eng
    await eng.dispose()


@pytest.fixture
def session_factory(engine):
    return async_sessionmaker(engine, expire_on_commit=False)

@pytest.fixture
async def client(session_factory):
    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def make_user(client):
    """Registers and logs in a user. Returns email, headers, and their wallet id."""

    async def _make(email: str, password: str = "password123"):
        r = await client.post(
            "/api/v1/auth/register", json={"email": email, "password": password}
        )
        assert r.status_code == 201, r.text
        account_id = r.json()["account"]["id"]
        r = await client.post(
            "/api/v1/auth/login", json={"email": email, "password": password}
        )
        assert r.status_code == 200, r.text
        token = r.json()["access_token"]
        return {
            "email": email,
            "headers": {"Authorization": f"Bearer {token}"},
            "account_id": account_id,
        }

    return _make