"""
Quantum Key Storage Model
Manages the lifecycle of quantum keys generated from KME servers
"""
import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Boolean, Integer, LargeBinary, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column
from ..database import Base
import enum


class KeyState(enum.Enum):
    """Quantum key lifecycle states"""
    GENERATED = "GENERATED"      # Key generated from KME
    STORED = "STORED"            # Key stored in database
    RESERVED = "RESERVED"        # Key reserved for encryption
    CONSUMED = "CONSUMED"        # Key used (one-time pad principle)
    EXPIRED = "EXPIRED"          # Key expired (not used in time)


class QuantumKey(Base):
    """
    Quantum keys generated from KME servers with full lifecycle tracking
    """
    __tablename__ = "quantum_keys"

    # Primary identification
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Key identifiers from KME servers
    kme1_key_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    kme2_key_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    
    # Key material (encrypted at rest in production)
    kme1_key_material: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    kme2_key_material: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    
    # Key metadata
    key_size_bits: Mapped[int] = mapped_column(Integer, nullable=False)
    algorithm: Mapped[str] = mapped_column(String(50), default="OTP-QKD")
    
    # Lifecycle management
    state: Mapped[KeyState] = mapped_column(SQLEnum(KeyState), default=KeyState.GENERATED, index=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    reserved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    
    # Usage tracking
    used_by_email: Mapped[str | None] = mapped_column(String(255))  # Email of user who consumed
    used_for_flow_id: Mapped[str | None] = mapped_column(String(255), index=True)  # Email flow ID
    
    # Source tracking
    source_kme1_sae: Mapped[str] = mapped_column(String(100))  # SAE ID for KME1
    source_kme2_sae: Mapped[str] = mapped_column(String(100))  # SAE ID for KME2
    
    # Audit trail
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<QuantumKey(id={self.id}, state={self.state.value}, size={self.key_size_bits}bits)>"
