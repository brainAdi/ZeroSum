import base64
import uuid
from datetime import datetime

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ledgerentry import LedgerEntry
from app.models.transactions import Transaction
from app.schemas.account import StatementEntry, StatementPage

def _encode_cursor(created_at:datetime, entry_id:uuid.UUID)->str:
    raw=f"{created_at.isoformat()}|{entry_id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()

def _decode_cursor(cursor:str)->tuple[datetime,uuid.UUID]:
    try:
        raw=base64.urlsafe_b64decode(cursor.encode()).decode()
        ts, entry_id=raw.split("|")
        return datetime.fromisoformat(ts),uuid.UUID(entry_id)
    except Exception:
        raise ValueError("Invalid Cursor")
    
async def get_statement_page (
    db:AsyncSession,
    account_id:uuid.UUID,
    limit:int,
    cursor:str|None,
)->StatementPage:
    stmt=(
        select(LedgerEntry,Transaction).
        join(Transaction,Transaction.id==LedgerEntry.transaction_id)
        .where(LedgerEntry.account_id==account_id)
        .order_by(LedgerEntry.created_at.desc(), LedgerEntry.id.desc())
        .limit(limit+1)
    )
    
    if cursor:
        c_at,c_id=_decode_cursor(cursor)
        stmt=stmt.where(
            # descending order of entries
            tuple_(LedgerEntry.created_at,LedgerEntry.id)<(c_at,c_id)
        )
    result=await db.execute(stmt)
    rows=result.all()
    has_more=len(rows)>limit
    rows=rows[:limit]
    
    items=[
        StatementEntry(
            entry_id=entry.id,
            transaction_id=txn.id,
            type=txn.type,
            description=txn.description,
            amount=entry.amount,
            created_at=entry.created_at
        ) for entry,txn in rows
    ]
    
    next_cursor:None
    if has_more:
        last=rows[-1][0]
        next_cursor=_encode_cursor(last.created_at, last.id)
    return StatementPage(items=items,next_cursor=next_cursor)