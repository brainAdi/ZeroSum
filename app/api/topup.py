from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.core.errors import (
    IdempotencyInProgressError, IdempotencyMismatchError, LedgerError,
)
from app.models.accounts import Account
from app.models.users import User
from app.schemas.transactions import TopUpRequest, TransactionOut
from app.services.idempotency import begin, finish, hash_request
from app.services.ledger import Movement, get_bank_account_id, post_transaction

router = APIRouter(prefix="/topups", tags=["topups"])


@router.post("", response_model=TransactionOut, status_code=201)
async def create_topup(
    body: TopUpRequest,
    idempotency_key: str = Header(min_length=8, max_length=255),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    account = await db.get(Account, body.account_id)
    if account is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found")
    if account.user_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not your account")

    request_hash = hash_request("POST /topups", body.model_dump(mode="json"))
    try:
        stored = await begin(db, user.id, idempotency_key, request_hash)
    except IdempotencyMismatchError:
        await db.rollback()
        raise HTTPException(422, "Idempotency-Key was already used with a different request")
    except IdempotencyInProgressError:
        await db.rollback()
        raise HTTPException(409, "A request with this Idempotency-Key is still in progress")
    if stored is not None:
        return JSONResponse(
            status_code=stored.status,
            content=stored.body,
            headers={"Idempotent-Replayed": "true"},
        )

    try:
        bank_id = await get_bank_account_id(db)
        txn = await post_transaction(
            db,
            type="TOPUP",
            movements=[Movement(bank_id, account.id, body.amount)],
            description=body.description or "Simulated top-up",
        )
        out = TransactionOut(
            id=txn.id, type=txn.type, status=txn.status,
            amount=body.amount, created_at=txn.created_at,
        ).model_dump(mode="json")
        await finish(db, user.id, idempotency_key, 201, out)
        await db.commit()  # ledger write and idempotency record commit together
    except LedgerError as e:
        await db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))

    return JSONResponse(status_code=201, content=out)