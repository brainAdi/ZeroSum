import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

class IdempotencyKey(Base):
    __tablename__="idempotency_keys"

    user_id: Mapped[uuid.UUID]=mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True
    )
    key: Mapped[str]=mapped_column(
        String(255), primary_key=True
    )
    request_hash: Mapped[str]=mapped_column(
        String(64), nullable=False
    )
    response_status: Mapped[int | None]= mapped_column(
        Integer, nullable=True
    )
    response_body: Mapped[dict | None]= mapped_column(
        JSONB, nullable=True
    )
    created_at: Mapped[datetime]=mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )