import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Text, LargeBinary, Integer, Enum, Boolean, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from ..database import Base
import enum

class EmailDirection(enum.Enum):
    SENT = "SENT"
    RECEIVED = "RECEIVED"

class SecurityLevel(enum.Enum):
    LEVEL_1 = "LEVEL_1"  # Quantum OTP (One-Time Pad) - Perfect secrecy
    LEVEL_2 = "LEVEL_2"  # Quantum AES - Symmetric encryption with quantum keys
    LEVEL_3 = "LEVEL_3"  # Post-Quantum Cryptography - Quantum-resistant algorithms
    LEVEL_4 = "LEVEL_4"  # Standard RSA - Traditional public key cryptography

class Email(Base):
    __tablename__ = "emails"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    flow_id: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    sender_email: Mapped[str] = mapped_column(String(255), ForeignKey("users.email"))
    receiver_email: Mapped[str] = mapped_column(String(255), ForeignKey("users.email"))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    subject: Mapped[str | None] = mapped_column(Text)
    body_encrypted: Mapped[str | None] = mapped_column(Text)  # Base64 encoded encrypted content
    
    # Encryption metadata fields
    encryption_key_id: Mapped[str | None] = mapped_column(String(255), index=True)  # Key ID from quantum pool
    encryption_algorithm: Mapped[str | None] = mapped_column(String(100))  # Algorithm used
    encryption_iv: Mapped[str | None] = mapped_column(Text)  # Initialization vector (for AES)
    encryption_auth_tag: Mapped[str | None] = mapped_column(Text)  # Authentication tag (for GCM)
    encryption_metadata: Mapped[dict | None] = mapped_column(JSON)  # Additional encryption metadata
    
    security_level: Mapped[int] = mapped_column(Integer, index=True)
    direction: Mapped[EmailDirection] = mapped_column(Enum(EmailDirection), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_starred: Mapped[bool] = mapped_column(Boolean, default=False)
    is_suspicious: Mapped[bool] = mapped_column(Boolean, default=False)
    gmail_message_id: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    user = relationship("User", foreign_keys=[user_id], back_populates="emails")
    sender = relationship("User", foreign_keys=[sender_email], primaryjoin="Email.sender_email == User.email", viewonly=True)
    receiver = relationship("User", foreign_keys=[receiver_email], primaryjoin="Email.receiver_email == User.email", viewonly=True)
    attachments = relationship("Attachment", back_populates="email", cascade="all, delete-orphan")
    key_usage_entries = relationship("KeyUsage", back_populates="email", cascade="all, delete-orphan")
