import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Boolean, ForeignKey, Integer, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship
from ..database import Base

class KeyUsage(Base):
    __tablename__ = "key_usage"

    # Use UUID string to match existing database schema
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email_id: Mapped[str] = mapped_column(String(36), ForeignKey("emails.id", ondelete="CASCADE"), index=True)
    key_id: Mapped[str] = mapped_column(String(255), index=True)
    algorithm: Mapped[str] = mapped_column(String(100))
    key_size: Mapped[int] = mapped_column(Integer)
    entropy_score: Mapped[float] = mapped_column(Float)
    source_kme: Mapped[str] = mapped_column(String(50))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Legacy fields for backwards compatibility
    flow_id: Mapped[str | None] = mapped_column(String(255))
    km1_key_id: Mapped[str | None] = mapped_column(String(255))
    km2_key_id: Mapped[str | None] = mapped_column(String(255))
    security_level: Mapped[int | None] = mapped_column(Integer)
    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_consumed: Mapped[bool] = mapped_column(Boolean, default=False)
    sender_sae_id: Mapped[str | None] = mapped_column(String(100))
    receiver_sae_id: Mapped[str | None] = mapped_column(String(100))

    email = relationship("Email", back_populates="key_usage_entries")
