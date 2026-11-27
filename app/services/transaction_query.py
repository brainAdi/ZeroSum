import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.accounts import Account
from app.models.ledgerentry import LedgerEntry
from app.models.transactions import Transaction
from app.schemas.transactions import TransactionDetail, TransactionEntryOut

async def get_transaction_detail(
    db:AsyncSession,
    transaction_id: uuid.UUID,
    user_id:uuid.UUID,
    
)->TransactionDetail | None:
    """Returns None if the transaction doesn't exist OR the user isn't a participant."""
    txn=await db.get(Transaction,transaction_id)
    if txn is None:
        return None
    
    result=await db.execute(
        select (LedgerEntry,Account)
        .join(Account,Account.id==LedgerEntry.account_id)
        .where(LedgerEntry.transaction_id==transaction_id)
        .order_by(LedgerEntry.amount)
    )
    
    rows=result.all()
    if not any(acc.user_id==user_id for _,acc in rows):
        return None
    
    return TransactionDetail(
        id=txn.id,
        type=txn.type,
        status=txn.status,
        amount=txn.amount,
        description=txn.description,
        reverse_transaction_id=txn.reverse_transaction_id,  
        created_at=txn.created_at,
        entries=[
            TransactionEntryOut(
                account_id=acc.id,
                account_type=acc.type,
                account_code=acc.code,
                amount=entry.amount,
                is_mine=(acc.user_id == user_id),
            )
            for entry, acc in rows
        ],
    )