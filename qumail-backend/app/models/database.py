"""
Database models for QuMail secure email system.
"""

from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, LargeBinary
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from app.database import Base
import uuid


class User(Base):
    """User model for authentication and profile management."""
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class OAuthToken(Base):
    """OAuth tokens for Gmail integration."""
    __tablename__ = "oauth_tokens"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_email = Column(String(255), nullable=False, index=True)
    encrypted_access_token = Column(Text, nullable=False)
    encrypted_refresh_token = Column(Text, nullable=True)
    token_type = Column(String(50), default="Bearer")
    expires_at = Column(DateTime(timezone=True), nullable=True)
    scopes = Column(Text, nullable=True)  # JSON array of scopes
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class SecurityAuditLog(Base):
    """Security audit log for tracking all security events."""
    __tablename__ = "security_audit_logs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_type = Column(String(100), nullable=False, index=True)
    user_id = Column(String(255), nullable=True, index=True)
    severity = Column(String(20), nullable=False, default="info")  # info, warning, error, critical
    description = Column(Text, nullable=False)
    details = Column(Text, nullable=True)  # JSON details
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class EncryptionSession(Base):
    """Track encryption sessions and key usage."""
    __tablename__ = "encryption_sessions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(String(255), nullable=False, unique=True, index=True)
    user_email = Column(String(255), nullable=False, index=True)
    security_level = Column(Integer, nullable=False)  # 1-4
    algorithm = Column(String(100), nullable=False)
    km1_key_id = Column(String(255), nullable=True)
    km2_key_id = Column(String(255), nullable=True)
    operation = Column(String(20), nullable=False)  # encrypt, decrypt
    status = Column(String(20), nullable=False, default="active")  # active, completed, failed
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)


class EmailMessage(Base):
    """Store encrypted email message metadata."""
    __tablename__ = "email_messages"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    message_id = Column(String(255), nullable=False, unique=True, index=True)
    user_email = Column(String(255), nullable=False, index=True)
    sender = Column(String(255), nullable=False)
    recipient = Column(String(255), nullable=False)
    subject = Column(Text, nullable=True)
    security_level = Column(Integer, nullable=False)
    encryption_algorithm = Column(String(100), nullable=False)
    encryption_session_id = Column(String(255), nullable=False)
    gmail_message_id = Column(String(255), nullable=True)  # Gmail's internal message ID
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    sent_at = Column(DateTime(timezone=True), nullable=True)


class KMServerStatus(Base):
    """Track KM server status and availability."""
    __tablename__ = "km_server_status"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    server_name = Column(String(50), nullable=False)  # KM1, KM2
    server_url = Column(String(255), nullable=False)
    status = Column(String(20), nullable=False)  # online, offline, error
    last_check = Column(DateTime(timezone=True), server_default=func.now())
    available_keys = Column(Integer, nullable=True)
    max_key_size = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)
    response_time_ms = Column(Integer, nullable=True)


class SystemHealth(Base):
    """System health monitoring."""
    __tablename__ = "system_health"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component = Column(String(100), nullable=False)  # database, km1, km2, gmail_api
    status = Column(String(20), nullable=False)  # healthy, degraded, unhealthy
    details = Column(Text, nullable=True)  # JSON details
    last_check = Column(DateTime(timezone=True), server_default=func.now())
    response_time_ms = Column(Integer, nullable=True)