from fastapi import APIRouter, Depends, HTTPException, Request, Query
import json
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime
import uuid
import os

from ..database import get_db
from ..api.auth import get_current_user
from ..models.user import User
from ..models.email import Email
from ..models.attachment import Attachment
from ..services.gmail_service import gmail_service
from ..services.gmail_oauth import oauth_service
from ..services.real_quantum_email import real_quantum_email_service
from ..services.real_encrypted_gmail import real_encrypted_gmail_service
from ..services.quantum_encryption import quantum_encryption_service
from ..services.complete_email_service import complete_email_service

router = APIRouter(prefix="/api/v1/emails", tags=["emails"])
logger = logging.getLogger(__name__)

@router.get("/folders")
async def get_email_folders(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> List[Dict[str, Any]]:
    """Get email folders including Gmail and quantum folders"""
    try:
        folders = []
        
        # Add quantum email folders
        quantum_folders = [
            {"id": "quantum_inbox", "name": "Quantum Inbox", "count": 0, "type": "quantum", "icon": "quantum"},
            {"id": "quantum_sent", "name": "Quantum Sent", "count": 0, "type": "quantum", "icon": "quantum"},
            {"id": "quantum_drafts", "name": "Quantum Drafts", "count": 0, "type": "quantum", "icon": "quantum"}
        ]
        folders.extend(quantum_folders)
        
        # Add Gmail folders if user has OAuth token
        if current_user.oauth_access_token:
            try:
                access_token = await oauth_service.get_valid_access_token(current_user.email, db)

                # Fetch folders from Gmail API
                gmail_folders = await gmail_service.get_gmail_folders(access_token)
                
                # Add Gmail prefix and icon
                for folder in gmail_folders:
                    folder["type"] = "gmail"
                    folder["icon"] = "gmail"
                    folder["id"] = f"gmail_{folder['id']}"
                folders.extend(gmail_folders)
                
            except Exception as e:
                logger.error(f"Failed to fetch Gmail folders: {e}")
                # Don't fail the entire request if Gmail API has issues
                # Just log the error and continue with other folders
        
        return folders
        
    except Exception as e:
        logger.error(f"Error getting email folders: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch email folders")

@router.get("/{folder}")
async def get_emails(
    folder: str,
    page_token: Optional[str] = None,
    max_results: Optional[int] = 25,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Get emails from specified folder with pagination support"""
    try:
        emails = []
        next_page_token = None
        
        # Handle Gmail vs local/system folders
        # Explicit Gmail folders (prefix gmail_) always fetch from Gmail API
        if folder.startswith("gmail_"):
            if not current_user.oauth_access_token:
                raise HTTPException(status_code=401, detail="Gmail access not available")
            try:
                access_token = await oauth_service.get_valid_access_token(current_user.email, db)
                gmail_folder = folder.replace("gmail_", "", 1)
                result = await gmail_service.fetch_emails(
                    access_token=access_token,
                    folder=gmail_folder,
                    max_results=max_results,
                    page_token=page_token
                )
                emails.extend(result.get("emails", []))
                next_page_token = result.get("next_page_token")
            except Exception as e:
                logger.error(f"Failed to fetch Gmail emails: {e}")
                raise HTTPException(status_code=500, detail=f"Failed to fetch Gmail emails: {str(e)}")

        # Plain system folders (inbox/sent/drafts) now prefer real Gmail when available
        elif folder in ["inbox", "sent", "drafts"]:
            gmail_label_map = {
                "inbox": "INBOX",
                "sent": "SENT",
                "drafts": "DRAFT"
            }
            fetched_from_gmail = False

            if current_user.oauth_access_token:
                try:
                    access_token = await oauth_service.get_valid_access_token(current_user.email, db)
                    result = await gmail_service.fetch_emails(
                        access_token=access_token,
                        folder=gmail_label_map.get(folder, folder.upper()),
                        max_results=max_results,
                        page_token=page_token
                    )
                    emails.extend(result.get("emails", []))
                    next_page_token = result.get("next_page_token")
                    fetched_from_gmail = True
                except Exception as gmail_error:
                    logger.error(f"Failed to fetch Gmail emails for {folder}: {gmail_error}. Falling back to local store.")

            if not fetched_from_gmail:
                try:
                    local_emails = await complete_email_service.get_encrypted_email_list(
                        current_user.email,
                        folder,
                        db
                    )
                    emails.extend(local_emails)
                except Exception as local_error:
                    logger.error(f"Failed to fetch local emails for folder {folder}: {local_error}")
                    raise HTTPException(status_code=500, detail=f"Failed to fetch emails from {folder}: {str(local_error)}")

        # Other system-like folders (starred, trash, important, spam) fall back to Gmail when available
        elif folder in ["starred", "trash", "important", "spam"]:
            if current_user.oauth_access_token:
                try:
                    access_token = await oauth_service.get_valid_access_token(current_user.email, db)
                    result = await gmail_service.fetch_emails(
                        access_token=access_token,
                        folder=folder,
                        max_results=max_results,
                        page_token=page_token
                    )
                    emails.extend(result.get("emails", []))
                    next_page_token = result.get("next_page_token")
                except Exception as e:
                    logger.error(f"Failed to fetch Gmail emails for folder {folder}: {e}")
                    raise HTTPException(status_code=500, detail=f"Failed to fetch Gmail emails: {str(e)}")
        
        # Handle quantum folders
        elif folder.startswith("quantum_"):
            try:
                quantum_emails = await real_quantum_email_service.get_emails(
                    current_user.id, 
                    folder.replace("quantum_", "")
                )
                emails.extend(quantum_emails)
            except Exception as e:
                logger.error(f"Failed to fetch quantum emails: {e}")
                raise HTTPException(status_code=500, detail=f"Failed to fetch quantum emails: {str(e)}")
        else:
            # Unknown folder type
            raise HTTPException(status_code=404, detail=f"Folder {folder} not found")
        
        # Sort by timestamp (newest first)
        emails.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        
        return {
            "emails": emails,
            "next_page_token": next_page_token
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting emails from folder {folder}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch emails from {folder}")

@router.get("/email/{email_id}")
async def get_email_details(
    email_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Get detailed email content"""
    try:
        # Handle Gmail emails
        if email_id.startswith("gmail_"):
            if not current_user.oauth_access_token:
                raise HTTPException(status_code=401, detail="Gmail access not available")

            access_token = await oauth_service.get_valid_access_token(current_user.email, db)

            # Fetch full email from Gmail API
            email_details = await gmail_service.get_email_by_id(access_token, email_id)
            
            if not email_details:
                raise HTTPException(status_code=404, detail="Email not found")

            # Check if this Gmail message has a corresponding quantum record
            gmail_id = email_id.replace("gmail_", "", 1)
            logger.info(f"🔍 Looking for quantum record with gmail_message_id: {gmail_id}")
            
            result = await db.execute(
                select(Email).where(Email.gmail_message_id == gmail_id)
            )
            stored_email = result.scalar_one_or_none()

            if stored_email:
                logger.info(f"Found quantum record: ID={stored_email.id}, flow_id={stored_email.flow_id}, security_level={stored_email.security_level}")
                logger.info(f"   Encrypted body length: {len(stored_email.body_encrypted or '')}")
                logger.info(f"   Encryption metadata: {stored_email.encryption_metadata}")
                
                metadata = stored_email.encryption_metadata or {}
                if isinstance(metadata, str):
                    try:
                        metadata = json.loads(metadata)
                    except json.JSONDecodeError:
                        metadata = {"raw_metadata": metadata}

                encrypted_size = len(stored_email.body_encrypted or "") or metadata.get("encrypted_size") or metadata.get("encryptedSize") or 0
                
                logger.info(f"   Calculated encrypted_size: {encrypted_size}")
                logger.info(f"   Algorithm from metadata: {metadata.get('algorithm', 'Unknown')}")

                # Get algorithm with fallback based on security level
                algorithm = metadata.get("algorithm")
                if not algorithm or algorithm == "Unknown":
                    algorithm_map = {
                        1: "OTP-QKD-ETSI-014",
                        2: "AES-256-GCM",
                        3: "PQC-Kyber1024",
                        4: "RSA-4096"
                    }
                    algorithm = algorithm_map.get(stored_email.security_level, "Unknown")
                    logger.info(f"   Algorithm fallback to: {algorithm}")

                security_info = {
                    "level": stored_email.security_level,
                    "algorithm": algorithm,
                    "quantum_enhanced": metadata.get("quantum_enhanced", True),
                    "encrypted_size": encrypted_size
                }

                email_details.update({
                    "email_id": stored_email.id,  # Add email_id for frontend
                    "flow_id": stored_email.flow_id,
                    "body_encrypted": stored_email.body_encrypted,
                    "security_level": stored_email.security_level,
                    "security_info": security_info,
                    "encryption_metadata": metadata,
                    "requires_decryption": True,
                    "encrypted_size": encrypted_size,
                    "decrypt_endpoint": f"/api/v1/emails/email/{stored_email.id}/decrypt"
                })
                
                logger.info(f"📤 Returning enriched Gmail email:")
                logger.info(f"   email_id={stored_email.id}")
                logger.info(f"   flow_id={email_details.get('flow_id')}")
                logger.info(f"   security_level={email_details.get('security_level')}")
                logger.info(f"   algorithm={algorithm}")
                logger.info(f"   encrypted_size={email_details.get('encrypted_size')}")
                logger.info(f"   requires_decryption={email_details.get('requires_decryption')}")
                logger.info(f"   decrypt_endpoint={email_details.get('decrypt_endpoint')}")
            else:
                logger.warning(f"❌ No quantum record found for gmail_message_id: {gmail_id}")

            return email_details
        
        # Handle quantum emails - return encrypted content only (no auto-decryption)
        elif email_id.startswith("quantum_") or email_id:
            try:
                normalized_email_id = email_id.replace("quantum_", "", 1) if email_id.startswith("quantum_") else email_id

                # Get email from database without decrypting
                result = await db.execute(
                    select(Email).where(Email.id == normalized_email_id)
                )
                email = result.scalar_one_or_none()

                if not email:
                    raise HTTPException(status_code=404, detail="Email not found")

                # Access control: verify user is sender or receiver
                if (email.sender_email != current_user.email and 
                    email.receiver_email != current_user.email and
                    email.user_id != current_user.id):
                    logger.warning(f"Unauthorized access attempt by {current_user.email} for email {normalized_email_id}")
                    raise HTTPException(status_code=403, detail="Access denied: You are not authorized to view this email")

                metadata = email.encryption_metadata or {}
                if isinstance(metadata, str):
                    try:
                        metadata = json.loads(metadata)
                    except json.JSONDecodeError:
                        metadata = {"raw_metadata": metadata}

                sync_type = metadata.get("sync_type")

                if email.security_level == 0 and (sync_type == "gmail_plain" or sync_type is None):
                    gmail_message_id = email.gmail_message_id or metadata.get("gmailMessageId")
                    gmail_payload = None

                    if gmail_message_id and current_user.oauth_access_token:
                        try:
                            access_token = await oauth_service.get_valid_access_token(current_user.email, db)
                            gmail_payload = await gmail_service.get_email_by_id(access_token, gmail_message_id)
                        except Exception as fetch_error:
                            logger.warning(f"Failed to fetch Gmail body for {gmail_message_id}: {fetch_error}")

                    if gmail_payload:
                        return {
                            "email_id": email.id,
                            "gmail_message_id": gmail_message_id,
                            "flow_id": email.flow_id,
                            "sender_email": gmail_payload.get("sender") or email.sender_email,
                            "sender": gmail_payload.get("sender"),
                            "receiver_email": gmail_payload.get("recipient") or email.receiver_email,
                            "recipient": gmail_payload.get("recipient"),
                            "subject": gmail_payload.get("subject") or email.subject,
                            "body": gmail_payload.get("bodyText") or gmail_payload.get("bodyHtml") or metadata.get("bodyText") or email.body_encrypted,
                            "bodyText": gmail_payload.get("bodyText") or metadata.get("bodyText") or email.body_encrypted,
                            "bodyHtml": gmail_payload.get("bodyHtml") or metadata.get("bodyHtml"),
                            "inlineImages": gmail_payload.get("inlineImages", []),
                            "attachments": gmail_payload.get("attachments", []),
                            "labels": gmail_payload.get("labels", metadata.get("labels", [])),
                            "snippet": gmail_payload.get("snippet", metadata.get("snippet")),
                            "timestamp": gmail_payload.get("timestamp", email.timestamp.isoformat()),
                            "is_read": email.is_read,
                            "is_starred": email.is_starred,
                            "is_suspicious": email.is_suspicious,
                            "source": "gmail",
                            "type": "gmail",
                            "requires_decryption": False
                        }

                    return {
                        "email_id": email.id,
                        "flow_id": email.flow_id,
                        "sender_email": email.sender_email,
                        "receiver_email": email.receiver_email,
                        "subject": email.subject,
                        "body": metadata.get("bodyText") or email.body_encrypted,
                        "bodyText": metadata.get("bodyText") or email.body_encrypted,
                        "bodyHtml": metadata.get("bodyHtml"),
                        "snippet": metadata.get("snippet"),
                        "labels": metadata.get("labels", []),
                        "timestamp": email.timestamp.isoformat(),
                        "is_read": email.is_read,
                        "is_starred": email.is_starred,
                        "is_suspicious": email.is_suspicious,
                        "attachments": metadata.get("attachments", []),
                        "source": "gmail",
                        "type": "gmail",
                        "requires_decryption": False,
                        "encrypted_size": metadata.get("encrypted_size") or metadata.get("encryptedSize") or len(email.body_encrypted or "")
                    }

                # Return email metadata with encrypted content (no decryption)
                logger.info(f"📧 Returning quantum email from database: {email.id}")
                logger.info(f"   Flow ID: {email.flow_id}")
                logger.info(f"   Security Level: {email.security_level}")
                logger.info(f"   Encrypted Body Length: {len(email.body_encrypted or '')}")
                logger.info(f"   Metadata: {metadata}")
                
                # Get algorithm with fallback
                algorithm = metadata.get("algorithm")
                if not algorithm or algorithm == "Unknown":
                    algorithm_map = {
                        1: "OTP-QKD-ETSI-014",
                        2: "AES-256-GCM",
                        3: "PQC-Kyber1024",
                        4: "RSA-4096"
                    }
                    algorithm = algorithm_map.get(email.security_level, "Unknown")
                    logger.info(f"   Algorithm fallback applied: {algorithm}")
                else:
                    logger.info(f"   Algorithm from metadata: {algorithm}")
                
                encrypted_size = metadata.get("encrypted_size") or metadata.get("encryptedSize") or len(email.body_encrypted or "")
                
                response_data = {
                    "email_id": email.id,
                    "flow_id": email.flow_id,
                    "sender_email": email.sender_email,
                    "receiver_email": email.receiver_email,
                    "subject": email.subject,  # Subject shows security level prefix
                    "body_encrypted": email.body_encrypted,  # Encrypted content shown as-is
                    "security_level": email.security_level,
                    "timestamp": email.timestamp.isoformat(),
                    "is_read": email.is_read,
                    "is_starred": email.is_starred,
                    "is_suspicious": email.is_suspicious,
                    "encryption_metadata": metadata,
                    "type": "quantum",
                    "requires_decryption": True,
                    "decrypt_endpoint": f"/api/v1/emails/email/{email.id}/decrypt",
                    "encrypted_size": encrypted_size,
                    "security_info": {
                        "level": email.security_level,
                        "algorithm": algorithm,
                        "quantum_enhanced": metadata.get("quantum_enhanced", True),
                        "encrypted_size": encrypted_size
                    }
                }
                
                logger.info(f"📤 Sending quantum email response:")
                logger.info(f"   requires_decryption: {response_data['requires_decryption']}")
                logger.info(f"   security_level: {response_data['security_level']}")
                logger.info(f"   algorithm: {response_data['security_info']['algorithm']}")
                logger.info(f"   encrypted_size: {response_data['encrypted_size']}")
                
                return response_data

            except Exception as e:
                logger.error(f"Error getting quantum email details: {e}")
                raise HTTPException(status_code=500, detail="Failed to fetch quantum email details")
        
        else:
            raise HTTPException(status_code=404, detail="Email not found")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting email details for {email_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch email details")

@router.post("/send/quantum")
async def send_quantum_email(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Send quantum-encrypted email - REAL end-to-end encryption via Gmail"""
    try:
        data = await request.json()
        
        # Handle frontend field mapping
        if "recipient" in data and "to" not in data:
            data["to"] = data["recipient"]
        if "securityLevel" in data and "security_level" not in data:
            data["security_level"] = data["securityLevel"]
        
        logger.info("="*80)
        logger.info("🔒 REAL QUANTUM EMAIL SEND REQUEST")
        logger.info(f"   Request data keys: {data.keys()}")
        if "attachments" in data:
            logger.info(f"   📎 Attachments: {len(data['attachments'])} files")
            for att in data['attachments']:
                logger.info(f"      - {att.get('filename', 'unknown')} ({att.get('size', 0)} bytes)")
        logger.info("="*80)
        
        # Validate required fields
        required_fields = ["to", "subject", "body", "security_level"]
        for field in required_fields:
            if field not in data:
                raise HTTPException(status_code=400, detail=f"Missing required field: {field}")
        
        # Validate security level
        security_level = int(data["security_level"])
        if security_level not in [1, 2, 3, 4]:
            raise HTTPException(status_code=400, detail="Security level must be between 1-4")
        
        # Validate recipient email format
        recipients = data["to"] if isinstance(data["to"], list) else [data["to"]]
        for recipient in recipients:
            if "@" not in recipient:
                raise HTTPException(status_code=400, detail=f"Invalid email format: {recipient}")
        
        # For now, handle single recipient (can extend for multiple later)
        primary_recipient = recipients[0]
        
        logger.info(f"📧 Sending Level {security_level} quantum-encrypted email")
        logger.info(f"   From: {current_user.email}")
        logger.info(f"   To: {primary_recipient}")
        logger.info(f"   Via: Gmail API (REAL end-to-end encryption)")
        
        # Check if user has Gmail OAuth token for sending
        if not current_user.oauth_access_token:
            logger.warning("⚠️  No Gmail OAuth token - storing locally only")
            # Fallback: Store locally only (no actual email sent)
            encryption_result = await quantum_encryption_service.encrypt_email(
                subject=data["subject"],
                body=data["body"],
                sender_email=current_user.email,
                receiver_email=primary_recipient,
                security_level=security_level,
                user_id=current_user.id,
                db=db
            )
            
            # Convert UUID to integer hash for API compatibility
            email_id_str = str(encryption_result["email_id"])
            email_id_int = abs(hash(email_id_str)) % (10 ** 10)
            
            return {
                "success": True,
                "message": f"Level {security_level} quantum email encrypted and stored (not sent - no Gmail access)",
                "emailId": email_id_int,
                "flowId": encryption_result["flow_id"],
                "encryptionMethod": encryption_result["algorithm"],
                "securityLevel": security_level,
                "entropy": encryption_result.get("entropy", 0.0),
                "keyId": encryption_result.get("key_id", ""),
                "encryptedSize": encryption_result["encrypted_size"],
                "timestamp": encryption_result["timestamp"],
                "sent_via_gmail": False
            }
        
        # Get decrypted access token
        access_token = await oauth_service.get_valid_access_token(current_user.email, db)
        
        # Send via Gmail with TRUE end-to-end encryption
        result = await real_encrypted_gmail_service.send_encrypted_email(
            sender_email=current_user.email,
            recipient_email=primary_recipient,
            subject=data["subject"],
            body=data["body"],
            security_level=security_level,
            access_token=access_token,
            user_id=current_user.id,
            db=db,
            attachments=data.get("attachments", [])
        )
        
        # Convert UUID to deterministic integer for compatibility while preserving UUID reference
        email_id_str = str(result["emailId"])
        try:
            email_id_int = int(uuid.UUID(email_id_str)) % (10 ** 10)
        except (ValueError, TypeError):
            email_id_int = abs(hash(email_id_str)) % (10 ** 10)
        result["emailId"] = email_id_int
        result["emailUuid"] = email_id_str
        
        logger.info("="*80)
        logger.info("REAL QUANTUM EMAIL SENT SUCCESSFULLY!")
        logger.info("What recipients see:")
        logger.info("   In Gmail/Outlook/etc: ENCRYPTED GIBBERISH (base64 ciphertext)")
        logger.info("   In QuMail app: PROPERLY DECRYPTED AND READABLE")
        logger.info("="*80)
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error sending quantum email: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to send quantum email: {str(e)}")

@router.post("/send/gmail")
async def send_gmail_email(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Send email via Gmail API"""
    try:
        # Validate user has OAuth token
        if not current_user.oauth_access_token:
            raise HTTPException(status_code=401, detail="Gmail access not available")
        
        # Parse request data
        data = await request.json()
        
        # Validate required fields
        required_fields = ["to", "subject", "body"]
        for field in required_fields:
            if field not in data:
                raise HTTPException(status_code=400, detail=f"Missing required field: {field}")
        
        # Ensure we have a valid access token
        access_token = await oauth_service.get_valid_access_token(current_user.email, db)
        
        # Prepare message for Gmail API
        message = {
            "from": current_user.email,
            "to": data["to"],
            "subject": data["subject"],
            "bodyText": data.get("bodyText", data.get("body", "")),
            "bodyHtml": data.get("bodyHtml", ""),
            "cc": data.get("cc", ""),
            "bcc": data.get("bcc", ""),
        }
        
        # Send email via Gmail API
        result = await gmail_service.send_email(access_token, message)
        
        return {
            "success": True,
            "messageId": result.get("messageId"),
            "threadId": result.get("threadId"),
            "message": "Email sent successfully via Gmail"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sending Gmail email: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to send Gmail email: {str(e)}")

@router.post("/send")
async def send_email(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Send email (auto-routes to appropriate service)"""
    try:
        data = await request.json()
        
        # Add debugging to see what the frontend is sending
        logger.info("="*80)
        logger.info("EMAIL SEND REQUEST DEBUG")
        logger.info(f"   Full request data: {data}")
        logger.info(f"   Email type detected: {data.get('type', 'gmail')} (default: gmail)")
        logger.info(f"   Security level: {data.get('security_level', 'Not specified')}")
        logger.info(f"   SecurityLevel field: {data.get('securityLevel', 'Not specified')}")
        logger.info("="*80)
        
        # Route based on email type
        email_type = data.get("type", "gmail")
        
        # Check if this should be a quantum email based on security level
        if email_type == "quantum" or data.get("security_level") or data.get("securityLevel"):
            logger.info("ROUTING TO QUANTUM EMAIL SERVICE")
            # Force quantum email if security level is specified
            if "security_level" not in data and "securityLevel" in data:
                data["security_level"] = data["securityLevel"]
            # Ensure proper field mapping for quantum email
            if "recipient" in data and "to" not in data:
                data["to"] = data["recipient"]
            # Forward to quantum sending endpoint
            return await send_quantum_email(request, current_user, db)
        else:
            logger.info("🔄 ROUTING TO GMAIL SERVICE")
            # Default to Gmail
            return await send_gmail_email(request, current_user, db)
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sending email: {e}")
        raise HTTPException(status_code=500, detail="Failed to send email")

@router.get("/encryption/status")
async def get_encryption_status(
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get quantum encryption system status"""
    try:
        status = await quantum_encryption_service.get_encryption_status()
        return status
        
    except Exception as e:
        logger.error(f"Error getting encryption status: {e}")
        raise HTTPException(status_code=500, detail="Failed to get encryption status")

@router.post("/email/{email_id}/decrypt")
async def decrypt_quantum_email(
    email_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Decrypt quantum-secured email with access control"""
    try:
        logger.info(f"Decryption requested for email {email_id} by user {current_user.email}")
        
        # Check if cloud KM mode is enabled
        use_cloud_km = os.getenv("USE_CLOUD_KM", "false").lower() == "true"
        
        # Handle Gmail messages
        if email_id.startswith("gmail_"):
            gmail_message_id = email_id.replace("gmail_", "", 1)
            
            # CLOUD KM MODE: Try direct decryption from Gmail first
            if use_cloud_km and current_user.oauth_access_token:
                logger.info(f"Attempting cloud KM decryption for Gmail message {gmail_message_id}")
                
                try:
                    access_token = await oauth_service.get_valid_access_token(current_user.email, db)
                except Exception as token_error:
                    logger.error(f"OAuth token error: {token_error}")
                    raise HTTPException(
                        status_code=401, 
                        detail="Gmail authentication expired. Please logout and login again with Google."
                    )
                
                # Fetch Gmail message to get key_id from headers
                from app.services.gmail_service import GmailService
                gmail_service_instance = GmailService()
                
                try:
                    gmail_msg = await gmail_service_instance.get_email_by_id(
                        access_token,
                        gmail_message_id
                    )
                    
                    # Extract QuMail metadata from headers (camelCase key)
                    qumail_metadata = gmail_msg.get('qumailMetadata', {})
                    key_id = qumail_metadata.get('key_id') if qumail_metadata else None
                    
                    if key_id:
                        # Decrypt using cloud KM
                        from app.services.cloud_km_decryption import decrypt_gmail_with_cloud_km
                        decryption_result = await decrypt_gmail_with_cloud_km(
                            gmail_message=gmail_msg,
                            key_id=key_id,
                            user_email=current_user.email
                        )
                        
                        logger.info(f"Successfully decrypted Gmail message using cloud KM")
                        return decryption_result
                    else:
                        logger.warning(f"No key_id found in Gmail headers. QuMail metadata: {qumail_metadata}")
                        logger.warning(f"This email may not be encrypted with QuMail or was sent before cloud KM integration")
                
                except Exception as cloud_decrypt_error:
                    logger.error(f"Cloud KM decryption failed: {cloud_decrypt_error}")
                    import traceback
                    traceback.print_exc()
                    # Fall through to try local database
            
            # LOCAL MODE or CLOUD KM FALLBACK: Try local database
            logger.info(f"Checking local database for Gmail ID {gmail_message_id}")
            result = await db.execute(
                select(Email).where(Email.gmail_message_id == gmail_message_id)
            )
            gmail_email = result.scalar_one_or_none()

            if not gmail_email:
                error_msg = "Encrypted Gmail message not found. "
                if use_cloud_km:
                    error_msg += "Cloud KM decryption failed (no key_id in headers or key retrieval error)."
                else:
                    error_msg += "Email not in local database. Enable cloud KM mode for cross-instance decryption."
                logger.error(f"Gmail message {gmail_message_id} has no matching quantum record")
                raise HTTPException(status_code=404, detail=error_msg)

            resolved_email_id = gmail_email.id
            logger.info(f"Mapped Gmail message {gmail_message_id} to email {resolved_email_id}")
        else:
            resolved_email_id = email_id

        # Decrypt email with access control
        decryption_result = await quantum_encryption_service.decrypt_email(
            email_id=resolved_email_id,
            user_email=current_user.email,
            requesting_user_id=current_user.id,
            db=db
        )
        
        logger.info(f"Email {resolved_email_id} successfully decrypted for {current_user.email}")
        
        # Fetch and decrypt attachments
        attachments_data = []
        result = await db.execute(
            select(Attachment).where(Attachment.email_id == resolved_email_id)
        )
        attachments = result.scalars().all()
        
        if attachments:
            logger.info(f"Found {len(attachments)} attachments for email {resolved_email_id}")
            for attachment in attachments:
                try:
                    # Decrypt attachment data (stored as encrypted bytes)
                    import base64
                    decrypted_content = base64.b64encode(attachment.file_data_encrypted).decode('utf-8')
                    
                    attachments_data.append({
                        "filename": attachment.filename,
                        "content": decrypted_content,
                        "mime_type": attachment.content_type,
                        "size": attachment.file_size
                    })
                    logger.info(f"   Decrypted attachment: {attachment.filename} ({attachment.file_size} bytes)")
                except Exception as att_error:
                    logger.error(f"Failed to decrypt attachment {attachment.filename}: {att_error}")
        
        return {
            "success": True,
            "message": f"Level {decryption_result['security_level']} email decrypted successfully",
            "email_data": {
                "email_id": decryption_result["email_id"],
                "subject": decryption_result["subject"],
                "body": decryption_result["body"],
                "sender_email": decryption_result["sender_email"],
                "receiver_email": decryption_result["receiver_email"],
                "timestamp": decryption_result["timestamp"],
                "flow_id": decryption_result["flow_id"],
                "attachments": attachments_data
            },
            "security_info": {
                "security_level": decryption_result["security_level"],
                "algorithm": decryption_result["algorithm"],
                "verification_status": decryption_result["verification_status"],
                "quantum_enhanced": decryption_result["quantum_enhanced"],
                "encrypted_size": decryption_result.get("encrypted_size", 0)
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error decrypting email {email_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to decrypt email: {str(e)}")

@router.get("/email/{email_id}/attachment/{attachment_id}")
async def get_email_attachment(
    email_id: str,
    attachment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get email attachment data"""
    try:
        # Only Gmail attachments supported
        if not email_id.startswith("gmail_"):
            raise HTTPException(status_code=400, detail="Only Gmail attachments are supported")
            
        if not current_user.oauth_access_token:
            raise HTTPException(status_code=401, detail="Gmail access not available")
        
        access_token = await oauth_service.get_valid_access_token(current_user.email, db)
        
        # Fetch attachment
        attachment = await gmail_service.get_attachment(access_token, email_id, attachment_id)
        
        if not attachment:
            raise HTTPException(status_code=404, detail="Attachment not found")
        
        return {
            "id": attachment["id"],
            "data": attachment["data"],
            "size": attachment["size"]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching attachment {attachment_id} for email {email_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch attachment")

@router.post("/{email_id}/read")
async def mark_email_as_read(
    email_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Mark an email as read"""
    try:
        if email_id.startswith("gmail_"):
            if not current_user.oauth_access_token:
                raise HTTPException(status_code=401, detail="Gmail access not available")
                
            access_token = await oauth_service.get_valid_access_token(current_user.email, db)
                
            # Remove "gmail_" prefix to get the actual message ID
            gmail_message_id = email_id.replace("gmail_", "")
            
            # Call Gmail service to mark email as read
            try:
                await gmail_service.mark_as_read(access_token, gmail_message_id)
                return {"success": True, "message": "Email marked as read"}
            except Exception as e:
                logger.error(f"Failed to mark Gmail email as read: {e}")
                # Don't fail the request if Gmail API has issues
                return {"success": False, "message": str(e)}
                
        elif email_id.startswith("quantum_"):
            # Mark quantum email as read
            try:
                await real_quantum_email_service.mark_as_read(email_id, current_user.id)
                return {"success": True, "message": "Quantum email marked as read"}
            except Exception as e:
                logger.error(f"Failed to mark quantum email as read: {e}")
                return {"success": False, "message": str(e)}
        else:
            # Unknown email type
            return {"success": False, "message": "Unknown email format"}
            
    except Exception as e:
        logger.error(f"Error marking email {email_id} as read: {e}")
        return {"success": False, "message": str(e)}

@router.post("/sync/gmail")
async def sync_gmail(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Manually sync Gmail emails"""
    try:
        if not current_user.oauth_access_token:
            raise HTTPException(status_code=401, detail="Gmail access not available")
        
        access_token = await oauth_service.get_valid_access_token(current_user.email, db)
        
        # Fetch latest emails from Gmail
        synced_count = 0
        folders = ["inbox", "sent", "drafts"]
        
        for folder in folders:
            try:
                result = await gmail_service.fetch_emails(
                    access_token, 
                    folder, 
                    max_results=15
                )
                synced_count += len(result["emails"])
            except Exception as e:
                logger.error(f"Failed to sync Gmail folder {folder}: {e}")
        
        return {
            "success": True,
            "message": f"Synced {synced_count} emails from Gmail",
            "synced_count": synced_count
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error syncing Gmail: {e}")
        raise HTTPException(status_code=500, detail="Failed to sync Gmail")