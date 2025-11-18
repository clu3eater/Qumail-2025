import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Boolean, ForeignKey, Enum, Text
from sqlalchemy.orm import Mapped, mapped_column
from ..database import Base
import enum

class IncidentType(enum.Enum):
    # Existing security events
    TAMPERING_DETECTED = "TAMPERING_DETECTED"
    SIGNATURE_INVALID = "SIGNATURE_INVALID"
    DECRYPTION_FAILED = "DECRYPTION_FAILED"
    KEY_NOT_FOUND = "KEY_NOT_FOUND"
    
    # System events
    SYSTEM_STARTUP = "SYSTEM_STARTUP"
    SYSTEM_SHUTDOWN = "SYSTEM_SHUTDOWN"
    SYSTEM_ERROR = "SYSTEM_ERROR"
    
    # Authentication events
    AUTH_FAILURE = "AUTH_FAILURE"
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    
    # API events
    API_ERROR = "API_ERROR"
    
    # Email events
    EMAIL_SENT = "EMAIL_SENT"
    
    # Encryption events
    ENCRYPTION_USED = "ENCRYPTION_USED"
    ENCRYPTION_ERROR = "ENCRYPTION_ERROR"
    DECRYPTION_USED = "DECRYPTION_USED"
    DECRYPTION_ERROR = "DECRYPTION_ERROR"
    
    # Security events
    SECURITY_ERROR = "SECURITY_ERROR"
    
    # Key management events
    KM_ERROR = "KM_ERROR"
    
    # Validation events
    VALIDATION_ERROR = "VALIDATION_ERROR"
    
    # Activity monitoring
    SUSPICIOUS_ACTIVITY = "SUSPICIOUS_ACTIVITY"
    RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"

class Severity(enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

class SecurityIncident(Base):
    __tablename__ = "security_incidents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_email: Mapped[str | None] = mapped_column(String(255), ForeignKey("users.email"))
    flow_id: Mapped[str | None] = mapped_column(String(255), index=True)
    incident_type: Mapped[IncidentType] = mapped_column(Enum(IncidentType))
    severity: Mapped[Severity] = mapped_column(Enum(Severity))
    details: Mapped[str | None] = mapped_column(Text)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
