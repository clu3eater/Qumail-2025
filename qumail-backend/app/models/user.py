import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Text, LargeBinary, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from ..database import Base

class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(255))

    oauth_access_token: Mapped[str | None] = mapped_column(Text)
    oauth_refresh_token: Mapped[str | None] = mapped_column(Text)
    oauth_token_expiry: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    rsa_public_key_pem: Mapped[str | None] = mapped_column(Text)
    rsa_private_key_pem: Mapped[str | None] = mapped_column(Text)

    kyber_public_key: Mapped[bytes | None] = mapped_column(LargeBinary)
    kyber_private_key: Mapped[bytes | None] = mapped_column(LargeBinary)
    dilithium_public_key: Mapped[bytes | None] = mapped_column(LargeBinary)
    dilithium_private_key: Mapped[bytes | None] = mapped_column(LargeBinary)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    last_login: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    emails = relationship("Email", foreign_keys="[Email.user_id]", back_populates="user", cascade="all, delete-orphan")
