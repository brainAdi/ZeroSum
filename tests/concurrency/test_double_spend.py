import asyncio

from sqlalchemy import text

N = 100
START = 1000
AMOUNT = 100


async def test_parallel_transfers_never_overdraw(client, make_user, session_factory):
    alice = await make_user("alice@example.com")
    bob = await make_user("bob@example.com")

    r = await client.post(
        "/api/v1/topups",
        json={"account_id": alice["account_id"], "amount": START},
        headers={**alice["headers"], "Idempotency-Key": "concurrency-topup-0001"},
    )
    assert r.status_code == 201

    async def send(i: int):
        return await client.post(
            "/api/v1/transfers",
            json={
                "from_account_id": alice["account_id"],
                "to_account_id": bob["account_id"],
                "amount": AMOUNT,
            },
            # every transfer is a different operation, so each gets its own key
            headers={**alice["headers"], "Idempotency-Key": f"concurrency-transfer-{i:04d}"},
        )

    results = await asyncio.gather(*[send(i) for i in range(N)], return_exceptions=True)

    codes = [r.status_code if not isinstance(r, Exception) else "crash" for r in results]
    ok = codes.count(201)
    insufficient = codes.count(402)
    print(f"\n201: {ok}, 402: {insufficient}, other: {N - ok - insufficient}")

    assert ok == START // AMOUNT
    assert insufficient == N - ok

    async with session_factory() as s:
        alice_bal = await s.scalar(
            text("SELECT cached_balance FROM accounts WHERE id = CAST(:i AS uuid)"),
            {"i": alice["account_id"]},
        )
        bob_bal = await s.scalar(
            text("SELECT cached_balance FROM accounts WHERE id = CAST(:i AS uuid)"),
            {"i": bob["account_id"]},
        )
        total = await s.scalar(text('SELECT SUM(amount) FROM "LedgerEntry"'))

    assert alice_bal == 0
    assert bob_bal == START
    assert total == 0