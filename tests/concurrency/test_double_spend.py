import asyncio

from sqlalchemy import text

N=100
START=1000
AMOUNT=100

async def test_parallel_transfer_never_overdraw(client, make_user, session_factory):
    alice=await make_user("alice@example.com")
    bob=await make_user("bob@example.com")
    
    request=await client.post("api/v1/topups",json={"account_id":alice["account_id"], "amount":START},headers=alice["headers"])
    assert request.status_code==201
    
    async def send():
        return await client.post("api/v1/transfers", json={"from_account_id":alice["account_id"], "to_account_id":bob["account_id"], "amount":AMOUNT}
                                 , headers=alice["headers"])
    results= await asyncio.gather(
        *[send() for  _ in range(N)], return_exceptions=True
    )
    