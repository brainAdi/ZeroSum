import uuid
from datetime import datetime

from pydantic import BaseModel, Field, model_validator

class TopUpRequest(BaseModel):
    account_id: uuid.UUID
    amount:int=Field(gt=0, le=100_000_000)
    description:str | None=Field(default=None, max_length=255)

class TransactionOut(BaseModel):
    id: uuid.UUID
    type:str
    status:str
    amount:int
    created_at:datetime
    
class TransferRequest(BaseModel):
    from_account_id:uuid.UUID
    to_account_id: uuid.UUID
    amount:int=Field(gt=0, le=100_000_000)
    description: str| None=Field(default=None, max_length=255)

    @model_validator(mode="after")
    def account_must_differ(self):
        if self.from_account_id==self.to_account_id:
            raise ValueError("Cannot transfer to same account")
        return self

class TransactionEntryOut(BaseModel):
    account_id:uuid.UUID
    account_type:str
    account_code:str|None
    amount:int
    is_mine:bool
    
class TransactionDetail(BaseModel):
    id:uuid.UUID
    type:str
    status:str
    amount:int
    description:str | None
    reverse_transaction_id: uuid.UUID | None
    created_at: datetime
    entries: list[TransactionEntryOut]

