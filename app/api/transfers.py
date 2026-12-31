from fastapi import APIRouter, Depends, HTTPException, status, Header
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.core.errors import AccountNotFoundError, InsufficientFundsError, LedgerError, IdempotencyMismatchError, IdempotencyInProgressError
from app.models.accounts import Account
from app.models.users import User
from app.schemas.transactions import TransactionOut, TransferRequest
from app.services.transfer import transfer
from app.services.idempotency import begin, finish, hash_request

router=APIRouter(prefix="/transfers", tags=["transfers"])

@router.post("",response_model=TransactionOut,status_code=201)
async def create_transfer(
    body:TransferRequest,
    idempotency_key:str=Header(min_length=8, max_length=255),
    db:AsyncSession=Depends(get_db),
    user:User=Depends(get_current_user),
):
    source=await db.get(Account, body.from_account_id)
    if source is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found")
    if source.user_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not your account")
    request_hash=hash_request("POST /transfers", body.model_dump(mode="json"))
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
            status_code=stored.status, content=stored.body,
            headers={"Idempotent-Replayed":"true"},
        )
    try:
        txn= await transfer (
            db,
            from_account_id=source.id,
            to_acccount_id=body.to_account_id,
            amount=body.amount,
            description=body.description,
        )
        out= TransactionOut(
            id=txn.id, type=txn.type, status=txn.status,
            amount=body.amount, created_at=txn.created_at,
        ).model_dump(mode="json")
        await finish(db, user.id,idempotency_key,201,out)
        await db.commit()
    except InsufficientFundsError:
        await db.rollback()
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED,"Insufficient Funds")
    except AccountNotFoundError:
        await db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found")
    except LedgerError as e:
        await db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))

    return JSONResponse(status_code=201, content=out)