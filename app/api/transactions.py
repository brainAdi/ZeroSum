import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.models.users import User
from app.schemas.transactions import TransactionDetail
from app.services.transaction_query import get_transaction_detail

router=APIRouter(prefix="/transactions", tags=["transactions"])

@router.get("/{transaction_id}", response_model=TransactionDetail)
async def read_transaction(
    transaction_id:uuid.UUID,
    db:AsyncSession=Depends(get_db),
    user:User=Depends(get_current_user)
):
    detail=await get_transaction_detail(db,transaction_id,user.id)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction Not Found")
    return detail