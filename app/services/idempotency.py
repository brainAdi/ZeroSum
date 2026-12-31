import hashlib
import json
import uuid
from dataclasses import dataclass
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import IdempotencyInProgressError, IdempotencyMismatchError
from app.models.idempotency import IdempotencyKey

@dataclass
class storedResponse:
    status: int
    body: str

def hash_request(route: str, payload: dict)->str:
    data=json.dumps({"route":route, "body":payload}, sort_keys=True, default=str)
    return hashlib.sha256(data.encode()).hexdigest()

async def begin(db: AsyncSession, user_id: uuid.UUID, key:str,  request_hash: str) -> storedResponse | None:
    claimed=await db.scalar(
        pg_insert(IdempotencyKey).
        values(user_id=user_id, key=key,request_hash=request_hash).
        on_conflict_do_nothing(index_elements=["user_id","key"]).
        returning(IdempotencyKey.key)
    )

    if claimed is not None:
        return None

    row= await db.scalar(
        select(IdempotencyKey).where(
            IdempotencyKey.user_id==user_id, IdempotencyKey.key==key
        )
    )

    if row.request_hash != request_hash:
        raise IdempotencyMismatchError()

    if row.response_status is None:
        raise IdempotencyInProgressError()

    return storedResponse(row.response_status,row.response_body)

async def finish(
        db: AsyncSession, user_id: uuid.UUID, key:str, status: int, body: dict
) -> None:
    await db.execute(
        update(IdempotencyKey).
        where(IdempotencyKey.key==key,IdempotencyKey.user_id==user_id).
        values(response_status=status, response_body=body)
    )