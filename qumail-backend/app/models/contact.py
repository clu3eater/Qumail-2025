import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Boolean, ForeignKey, LargeBinary, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from ..database import Base

class Contact(Base):
    __tablename__ = "contacts"
    __table_args__ = (
        UniqueConstraint("user_email", "contact_email", name="uq_user_contact"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_email: Mapped[str] = mapped_column(String(255), ForeignKey("users.email", ondelete="CASCADE"), index=True)
    contact_email: Mapped[str] = mapped_column(String(255), index=True)
    display_name: Mapped[str | None] = mapped_column(String(255))
    rsa_public_key_pem: Mapped[str | None] = mapped_column(String)
    kyber_public_key: Mapped[bytes | None] = mapped_column(LargeBinary)
    dilithium_public_key: Mapped[bytes | None] = mapped_column(LargeBinary)
    last_communication: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_qumail_user: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
