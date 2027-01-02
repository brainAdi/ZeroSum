import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError


async def _make_entry(client, make_user):
    alice = await make_user("alice@example.com")
    r = await client.post(
        "/api/v1/topups",
        json={"account_id": alice["account_id"], "amount": 5000},
        headers={**alice["headers"], "Idempotency-Key": "append-only-topup-1"},
    )
    assert r.status_code == 201


async def test_ledger_entries_cannot_be_updated(client, make_user, session_factory):
    await _make_entry(client, make_user)
    async with session_factory() as s:
        with pytest.raises(DBAPIError, match="append-only"):
            await s.execute(text('UPDATE "LedgerEntry" SET amount = amount + 1'))
        await s.rollback()


async def test_ledger_entries_cannot_be_deleted(client, make_user, session_factory):
    await _make_entry(client, make_user)
    async with session_factory() as s:
        with pytest.raises(DBAPIError, match="append-only"):
            await s.execute(text('DELETE FROM "LedgerEntry"'))
        await s.rollback()