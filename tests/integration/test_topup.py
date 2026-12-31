from sqlalchemy import text


async def test_topup_updates_balance_and_ledger_sums_to_zero(
    client, make_user, session_factory
):
    alice = await make_user("alice@example.com")

    r = await client.post(
        "/api/v1/topups",
        json={"account_id": alice["account_id"], "amount": 100000},
        headers={**alice["headers"], "Idempotency-Key": "smoke-topup-0001"},
    )
    assert r.status_code == 201

    r = await client.get(
        f"/api/v1/accounts/{alice['account_id']}/balance", headers=alice["headers"]
    )
    assert r.json()["balance"] == 100000

    async with session_factory() as s:
        total = await s.scalar(text('SELECT SUM(amount) FROM "LedgerEntry"'))
        bank = await s.scalar(
            text("SELECT cached_balance FROM accounts WHERE code = 'BANK'")
        )
    assert total == 0
    assert bank == -100000