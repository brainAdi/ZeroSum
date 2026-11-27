import uuid
from datetime import datetime 
from pydantic import BaseModel

class BalanceOut(BaseModel):
    account_id: uuid.UUID
    currency: str
    balance: int
    
class StatementEntry(BaseModel):
    entry_id:uuid.UUID
    transaction_id:uuid.UUID
    type:str
    description:str | None
    amount:int
    created_at:datetime
    
class StatementPage(BaseModel):
    items: list[StatementEntry]
    next_cursor:str | None