import asyncio


def _balance_url(account_id):
    return f"/api/v1/accounts/{account_id}/balance"


async def test_replayed_topup_credits_once(client, make_user):
    alice = await make_user("alice@example.com")
    headers = {**alice["headers"], "Idempotency-Key": "topup-key-0001"}
    body = {"account_id": alice["account_id"], "amount": 5000}

    r1 = await client.post("/api/v1/topups", json=body, headers=headers)
    r2 = await client.post("/api/v1/topups", json=body, headers=headers)

    assert r1.status_code == r2.status_code == 201
    assert r1.json() == r2.json()
    assert r2.headers["Idempotent-Replayed"] == "true"
    bal = await client.get(_balance_url(alice["account_id"]), headers=alice["headers"])
    assert bal.json()["balance"] == 5000


async def test_same_key_different_payload_is_422(client, make_user):
    alice = await make_user("alice@example.com")
    headers = {**alice["headers"], "Idempotency-Key": "topup-key-0002"}
    r1 = await client.post(
        "/api/v1/topups", json={"account_id": alice["account_id"], "amount": 5000}, headers=headers
    )
    r2 = await client.post(
        "/api/v1/topups", json={"account_id": alice["account_id"], "amount": 9999}, headers=headers
    )
    assert r1.status_code == 201
    assert r2.status_code == 422


async def test_missing_key_is_rejected(client, make_user):
    alice = await make_user("alice@example.com")
    r = await client.post(
        "/api/v1/topups",
        json={"account_id": alice["account_id"], "amount": 5000},
        headers=alice["headers"],
    )
    assert r.status_code == 422


async def test_parallel_requests_with_same_key_move_money_once(client, make_user):
    alice = await make_user("alice@example.com")
    bob = await make_user("bob@example.com")
    await client.post(
        "/api/v1/topups",
        json={"account_id": alice["account_id"], "amount": 1000},
        headers={**alice["headers"], "Idempotency-Key": "topup-key-0003"},
    )

    headers = {**alice["headers"], "Idempotency-Key": "transfer-key-0001"}
    body = {"from_account_id": alice["account_id"], "to_account_id": bob["account_id"], "amount": 100}
    results = await asyncio.gather(
        *[client.post("/api/v1/transfers", json=body, headers=headers) for _ in range(10)]
    )

    assert all(r.status_code == 201 for r in results)
    assert len({r.json()["id"] for r in results}) == 1   # one transaction
    bal = await client.get(_balance_url(alice["account_id"]), headers=alice["headers"])
    assert bal.json()["balance"] == 900                   # debited once