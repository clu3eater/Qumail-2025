"""
Complete Email Service with Real Quantum Encryption
Integrates KMS, encryption, Gmail, and database
"""
import logging
import uuid
import base64
import json
import re
from datetime import datetime
from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from email.utils import parseaddr

from ..models.email import Email, EmailDirection
from ..models.key_usage import KeyUsage
from ..models.user import User
from .encryption.complete_encryption_service import complete_encryption_service
from .encryption.quantum_key_pool import quantum_key_pool
from .gmail_service import GmailService

logger = logging.getLogger(__name__)

class CompleteEmailService:
    """
    Complete email service with real quantum encryption
    - Encrypts emails before storing in Gmail
    - Stores encryption metadata in local database
    - Decrypts emails only in QuMail app
    """
    
    def __init__(self):
        self.encryption_service = complete_encryption_service
        self.key_pool = quantum_key_pool
        self.gmail_service = None  # Initialized per user
    
    async def send_encrypted_email(
        self,
        sender_email: str,
        sender_user_id: int,  # INTEGER user ID for proper access control
        recipient_email: str,
        subject: str,
        body: str,
        security_level: int,
        cc: Optional[str] = None,
        bcc: Optional[str] = None,
        db: AsyncSession = None,
        gmail_credentials: Dict = None
    ) -> Dict[str, Any]:
        """
        Send email with specified security level encryption
        
        Flow:
        1. Encrypt subject and body with chosen security level
        2. Store encryption metadata in local database
        3. Send encrypted content to Gmail
        4. Gmail stores only encrypted data
        """
        try:
            logger.info(f"Sending encrypted email with security level {security_level}")
            
            # Prepare message for encryption
            message_data = {
                'subject': subject,
                'body': body,
                'from': sender_email,
                'to': recipient_email,
                'cc': cc,
                'bcc': bcc,
                'timestamp': datetime.utcnow().isoformat()
            }
            
            message_json = json.dumps(message_data)
            # Encryption functions expect STRING not bytes
            
            # Encrypt based on security level (Level 4 = no encryption)
            if security_level == 4:
                # Level 4: No encryption - store plain text body directly
                flow_id = str(uuid.uuid4())
                encryption_result = {
                    'encrypted_content': body,  # Store plain body, not JSON
                    'algorithm': 'NONE',
                    'signature': '',
                    'metadata': {
                        'flow_id': flow_id,
                        'security_level': 4,
                        'encryption_enabled': False,
                        'description': 'Plain text email - no encryption applied'
                    }
                }
                metadata = encryption_result['metadata']
                encrypted_data = body  # Use plain body
            elif security_level == 1:
                encryption_result = await self.encryption_service.encrypt_level_1_otp(message_json, sender_email)
                flow_id = encryption_result['metadata'].get('flow_id', str(uuid.uuid4()))
                metadata = encryption_result.get('metadata', {})
                encrypted_data = encryption_result.get('encrypted_content', encryption_result.get('encrypted_data'))
            elif security_level == 2:
                encryption_result = await self.encryption_service.encrypt_level_2_aes(message_json, sender_email)
                flow_id = encryption_result['metadata'].get('flow_id', str(uuid.uuid4()))
                metadata = encryption_result.get('metadata', {})
                encrypted_data = encryption_result.get('encrypted_content', encryption_result.get('encrypted_data'))
            elif security_level == 3:
                encryption_result = await self.encryption_service.encrypt_level_3_pqc(message_json, sender_email)
                flow_id = encryption_result['metadata'].get('flow_id', str(uuid.uuid4()))
                metadata = encryption_result.get('metadata', {})
                encrypted_data = encryption_result.get('encrypted_content', encryption_result.get('encrypted_data'))
            else:
                raise ValueError(f"Invalid security level: {security_level}")
            
            # Create email record in database with encryption metadata
            # Store signature in metadata so it's available during decryption
            if encryption_result.get('signature'):
                metadata['signature'] = encryption_result['signature']
            
            # For Level 4, use original subject (no encryption indicator)
            email_subject = subject if security_level == 4 else f"[ENCRYPTED-L{security_level}] {subject[:50]}..."
            
            email = Email(
                flow_id=flow_id,
                user_id=sender_user_id,  # Use INTEGER user ID for access control matching
                sender_email=sender_email,
                receiver_email=recipient_email,
                subject=email_subject,
                body_encrypted=encrypted_data,
                security_level=security_level,
                direction=EmailDirection.SENT,
                timestamp=datetime.utcnow(),
                is_read=False,
                is_starred=False,
                is_suspicious=False,
                # Store encryption metadata
                encryption_key_id=metadata.get('key_id', metadata.get('key_ids', {}).get('km1', '')),
                encryption_algorithm=encryption_result.get('algorithm'),
                encryption_iv=metadata.get('nonce'),  # 'nonce' in tested functions
                encryption_auth_tag=encryption_result.get('signature'),  # 'signature' in tested functions
                encryption_metadata=json.dumps(metadata)  # Now includes signature
            )
            
            db.add(email)
            await db.flush()  # Get email ID
            
            # Record key usage (skip for Level 4 as no keys are used)
            if security_level != 4:
                key_usage = KeyUsage(
                    email_id=email.id,
                    key_id=metadata.get('key_id', metadata.get('key_ids', {}).get('km1', '')),
                    algorithm=encryption_result.get('algorithm'),
                    key_size=len(message_json),
                    entropy_score=metadata.get('entropy', 0.0),
                    source_kme='KME1',
                    timestamp=datetime.utcnow()
                )
                db.add(key_usage)
            
            # Send email via Gmail
            if gmail_credentials:
                try:
                    from .gmail_service import gmail_service
                    
                    # For Level 4, send as plain text directly to Gmail
                    if security_level == 4:
                        # Plain text email - no encryption wrapper
                        email_subject_to_send = subject
                        email_body_to_send = body
                        logger.info(f"Sending Level 4 email as plain text to Gmail")
                    else:
                        # Encrypted email with QuMail wrapper
                        email_subject_to_send = f"[QuMail Encrypted L{security_level}]"
                        email_body_to_send = f"""
This is a QuMail encrypted email (Security Level {security_level}).

To read this email, please use the QuMail application.

Encryption Details:
- Algorithm: {encryption_result['algorithm']}
- Key ID: {encryption_result.get('key_id', 'N/A')}
- Flow ID: {flow_id}

Encrypted Content:
{encrypted_data[:100]}...

This email cannot be decrypted by standard email clients.
"""
                    
                    # Get a valid access token (automatically refreshes if expired)
                    from .gmail_oauth import oauth_service
                    access_token = await oauth_service.get_valid_access_token(sender_email, db)
                    
                    # Prepare custom headers with encryption metadata
                    custom_headers = {}
                    if security_level != 4:
                        # Extract key_id from metadata
                        key_id = metadata.get('key_id', '')
                        logger.info(f"CLOUD KM: Preparing email headers with key_id: {key_id}")
                        logger.info(f"   Full metadata: {metadata}")
                        
                        # Add QuMail encryption metadata as custom headers
                        custom_headers = {
                            'X-QuMail-Encrypted': 'true',
                            'X-QuMail-Version': '1.0',
                            'X-QuMail-Security-Level': str(security_level),
                            'X-QuMail-Algorithm': encryption_result['algorithm'],
                            'X-QuMail-Flow-ID': flow_id,
                            'X-QuMail-Key-ID': key_id,
                            'X-QuMail-Encrypted-Data': encrypted_data[:500]  # First 500 chars in header
                        }
                        logger.info(f"CLOUD KM: Custom headers prepared: X-QuMail-Key-ID={key_id}")
                        # Add signature if present
                        if metadata.get('signature'):
                            custom_headers['X-QuMail-Signature'] = metadata['signature'][:200]
                        # Add nonce/IV if present
                        if metadata.get('nonce'):
                            custom_headers['X-QuMail-Nonce'] = metadata['nonce']
                    
                    # Prepare message for Gmail API
                    message = {
                        'from': sender_email,
                        'to': recipient_email,
                        'subject': email_subject_to_send,
                        'bodyText': email_body_to_send,
                        'bodyHtml': email_body_to_send.replace('\n', '<br>'),
                        'cc': cc,
                        'bcc': bcc,
                        'headers': custom_headers  # Add custom headers
                    }
                    
                    # Send via Gmail
                    result = await gmail_service.send_email(access_token, message)
                    gmail_message_id = result.get('messageId')
                    
                    # Store Gmail message ID
                    email.gmail_message_id = gmail_message_id
                    
                    logger.info(f"Email sent via Gmail (Level {security_level}): {gmail_message_id}")
                    
                except Exception as gmail_error:
                    logger.error(f"Gmail send failed: {gmail_error}")
                    # Continue even if Gmail fails - email is stored locally
            
            await db.commit()
            
            logger.info(f"Encrypted email created successfully: {flow_id}")
            
            return {
                'success': True,
                'email_id': email.id,
                'flow_id': flow_id,
                'encryption_details': {
                    'algorithm': encryption_result.get('algorithm'),
                    'security_level': security_level,
                    'key_id': metadata.get('key_id', metadata.get('key_ids', {}).get('km1', '')),
                    'encrypted_size': len(encrypted_data)
                },
                'gmail_message_id': email.gmail_message_id,
                'timestamp': email.timestamp.isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error sending encrypted email: {e}")
            if db:
                await db.rollback()
            raise Exception(f"Failed to send encrypted email: {e}")
    
    async def receive_and_decrypt_email(
        self,
        email_id: str,  # UUID string
        db: AsyncSession
    ) -> Dict[str, Any]:
        """
        Receive and decrypt email - ONLY in QuMail app
        
        Flow:
        1. Fetch email from database
        2. Get encryption metadata
        3. Decrypt using appropriate security level
        4. Return plaintext ONLY to QuMail app
        """
        try:
            # Fetch email from database
            stmt = select(Email).where(Email.id == email_id)
            result = await db.execute(stmt)
            email = result.scalar_one_or_none()
            
            if not email:
                raise Exception(f"Email {email_id} not found")
            
            logger.info(f"Decrypting email {email_id} with security level {email.security_level}")
            
            # Build metadata dict from stored fields
            metadata = {
                'flow_id': email.flow_id,
                'key_id': email.encryption_key_id,
                'algorithm': email.encryption_algorithm,
                'nonce': email.encryption_iv,
                'auth_tag': email.encryption_auth_tag
            }
            
            # Add any extra metadata from JSON field (already a dict, no need to parse)
            if email.encryption_metadata:
                metadata.update(email.encryption_metadata)  # Already a dict from JSON column
            
            # Decrypt based on security level using TESTED functions
            if email.security_level == 4:
                # Level 4: No encryption - body is already plain text
                decrypted_json = email.body_encrypted
                message_data = {
                    'subject': email.subject,
                    'body': email.body_encrypted,
                    'from': email.sender_email,
                    'to': email.receiver_email,
                    'timestamp': email.timestamp.isoformat()
                }
                logger.info(f"Level 4 email - no decryption needed")
            elif email.security_level == 1:
                decrypted_bytes = await self.encryption_service.decrypt_level_1_otp(
                    email.body_encrypted,
                    metadata,
                    email.receiver_email
                )
                decrypted_json = decrypted_bytes.decode('utf-8')
                message_data = json.loads(decrypted_json)
            elif email.security_level == 2:
                decrypted_bytes = await self.encryption_service.decrypt_level_2_aes(
                    email.body_encrypted,
                    metadata,
                    email.receiver_email
                )
                decrypted_json = decrypted_bytes.decode('utf-8')
                message_data = json.loads(decrypted_json)
            elif email.security_level == 3:
                decrypted_bytes = await self.encryption_service.decrypt_level_3_pqc(
                    email.body_encrypted,
                    metadata,
                    email.receiver_email
                )
                decrypted_json = decrypted_bytes.decode('utf-8')
                message_data = json.loads(decrypted_json)
            else:
                raise ValueError(f"Invalid security level: {email.security_level}")
            
            # Mark as read
            email.is_read = True
            await db.commit()
            
            logger.info(f"Email {email_id} decrypted successfully")
            
            return {
                'success': True,
                'email_id': email.id,
                'flow_id': email.flow_id,
                'subject': message_data.get('subject'),
                'body': message_data.get('body'),
                'from': message_data.get('from'),
                'to': message_data.get('to'),
                'cc': message_data.get('cc'),
                'bcc': message_data.get('bcc'),
                'timestamp': message_data.get('timestamp'),
                'security_level': email.security_level,
                'algorithm': email.encryption_algorithm,
                'decrypted_at': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error decrypting email {email_id}: {e}")
            raise Exception(f"Failed to decrypt email: {e}")
    
    async def get_encrypted_email_list(
        self,
        user_email: str,
        folder: str,
        db: AsyncSession
    ) -> list:
        """
        Get list of encrypted emails (metadata only, no decryption)
        """
        try:
            # Determine direction based on folder
            if folder == 'sent':
                direction = EmailDirection.SENT
                email_filter = Email.sender_email == user_email
            else:  # inbox
                direction = EmailDirection.RECEIVED
                email_filter = Email.receiver_email == user_email
            
            # Query emails
            stmt = select(Email).where(
                email_filter,
                Email.direction == direction
            ).order_by(Email.timestamp.desc())
            
            result = await db.execute(stmt)
            emails = result.scalars().all()
            
            # Return metadata only (no decryption)
            email_list = []
            for email in emails:
                metadata = email.encryption_metadata or {}
                if isinstance(metadata, str):
                    try:
                        metadata = json.loads(metadata)
                    except json.JSONDecodeError:
                        metadata = {'raw_metadata': metadata}

                is_encrypted = email.security_level in (1, 2, 3, 4)
                snippet = metadata.get('snippet') or ''
                if not snippet and email.body_encrypted:
                    snippet = (email.body_encrypted[:160] + '...') if len(email.body_encrypted) > 160 else email.body_encrypted
                if is_encrypted and email.encryption_algorithm:
                    snippet = f"Encrypted with {email.encryption_algorithm}"

                email_list.append({
                    'id': email.id,
                    'flow_id': email.flow_id,
                    'from': email.sender_email,
                    'to': email.receiver_email,
                    'subject': email.subject,
                    'snippet': snippet,
                    'timestamp': email.timestamp.isoformat(),
                    'read': email.is_read,
                    'security_level': email.security_level,
                    'encrypted': is_encrypted,
                    'source': metadata.get('source', 'qumail' if is_encrypted else 'gmail'),
                    'labels': metadata.get('labels', []),
                    'gmailMessageId': email.gmail_message_id,
                    'hasAttachments': metadata.get('hasAttachments', False),
                    'senderDisplay': metadata.get('senderDisplay', email.sender_email),
                    'receiverDisplay': metadata.get('receiverDisplay', email.receiver_email)
                })

            return email_list
            
        except Exception as e:
            logger.error(f"Error getting email list: {e}")
            raise
    
    async def sync_gmail_encrypted_emails(
        self,
        user_email: str,
        gmail_credentials: Dict,
        db: AsyncSession
    ) -> Dict[str, Any]:
        """
        Sync encrypted emails from Gmail
        - Fetch encrypted emails from Gmail
        - Store in local database with encryption metadata
        """
        try:
            from .gmail_service import gmail_service
            from .gmail_oauth import oauth_service
            
            # Get a valid access token (automatically refreshes if expired)
            access_token = await oauth_service.get_valid_access_token(user_email, db)
            
            # Fetch emails from Gmail using valid access token
            gmail_result = await gmail_service.fetch_emails(access_token, folder="INBOX", max_results=50)
            gmail_messages = gmail_result.get("emails", [])

            synced_total = 0
            encrypted_synced = 0

            # Resolve current user to associate stored messages
            user_result = await db.execute(select(User).where(User.email == user_email))
            user = user_result.scalar_one_or_none()
            if not user:
                raise ValueError(f"User {user_email} not found in database")

            for gmail_msg in gmail_messages:
                gmail_message_id = gmail_msg.get('id')
                if not gmail_message_id:
                    continue

                # Skip if already stored locally
                existing_result = await db.execute(
                    select(Email).where(Email.gmail_message_id == gmail_message_id)
                )
                if existing_result.scalar_one_or_none():
                    continue

                subject = gmail_msg.get('subject') or '(No subject)'
                body_html = gmail_msg.get('bodyHtml')
                body_text = gmail_msg.get('bodyText') or gmail_msg.get('snippet') or ''
                if not body_text and body_html:
                    # Basic HTML to text fallback
                    body_text = re.sub('<[^<]+?>', '', body_html)

                sender_display = gmail_msg.get('sender') or gmail_msg.get('from') or gmail_msg.get('from_email') or ''
                recipient_display = gmail_msg.get('recipient') or user_email
                sender_name, sender_email = parseaddr(sender_display)
                receiver_name, receiver_email = parseaddr(recipient_display)
                if not sender_email:
                    sender_email = sender_display
                if not receiver_email:
                    receiver_email = user_email

                metadata = {
                    'source': 'gmail',
                    'labels': gmail_msg.get('labels', []),
                    'threadId': gmail_msg.get('threadId'),
                    'messageIdHeader': gmail_msg.get('messageId'),
                    'snippet': gmail_msg.get('snippet'),
                    'hasAttachments': gmail_msg.get('hasAttachments', False),
                    'bodyText': body_text,
                    'bodyHtml': body_html,
                    'attachments': gmail_msg.get('attachments', []),
                    'gmailMessageId': gmail_message_id
                }
                if sender_name:
                    metadata['senderName'] = sender_name
                metadata['senderDisplay'] = sender_display
                if receiver_name:
                    metadata['receiverName'] = receiver_name
                metadata['receiverDisplay'] = recipient_display

                is_qumail_encrypted = '[QuMail Encrypted' in subject
                security_level = 0
                encryption_algorithm = None
                encryption_key_id = None
                flow_id = None

                if is_qumail_encrypted:
                    encrypted_synced += 1
                    level_match = re.search(r'L(\d)', subject)
                    if level_match:
                        security_level = int(level_match.group(1))
                    else:
                        security_level = 1
                    algorithm_match = re.search(r'Algorithm:\s*(.+)', body_text)
                    if algorithm_match:
                        encryption_algorithm = algorithm_match.group(1).strip()
                    key_match = re.search(r'Key ID:\s*(.+)', body_text)
                    if key_match:
                        encryption_key_id = key_match.group(1).strip()
                    flow_match = re.search(r'Flow ID:\s*(.+)', body_text)
                    if flow_match:
                        flow_id = flow_match.group(1).strip()
                    metadata['sync_type'] = 'qumail_encrypted'
                else:
                    metadata['sync_type'] = 'gmail_plain'

                if not flow_id:
                    flow_id = f"gmail:{gmail_message_id}"

                timestamp_str = gmail_msg.get('timestamp')
                timestamp = datetime.utcnow()
                if timestamp_str:
                    try:
                        timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                    except Exception:
                        pass

                body_content = body_html or body_text or ''

                email_record = Email(
                    flow_id=flow_id,
                    user_id=user.id,
                    sender_email=sender_email,
                    receiver_email=receiver_email,
                    subject=subject,
                    body_encrypted=body_content,
                    security_level=security_level,
                    direction=EmailDirection.RECEIVED,
                    timestamp=timestamp,
                    is_read=gmail_msg.get('isRead', False),
                    is_starred=gmail_msg.get('isStarred', False),
                    is_suspicious=False,
                    gmail_message_id=gmail_message_id,
                    encryption_key_id=encryption_key_id,
                    encryption_algorithm=encryption_algorithm,
                    encryption_iv=None,
                    encryption_auth_tag=None,
                    encryption_metadata=metadata
                )

                db.add(email_record)
                synced_total += 1

            await db.commit()

            return {
                'success': True,
                'synced_count': synced_total,
                'encrypted_synced': encrypted_synced,
                'total_messages': len(gmail_messages)
            }
            
        except Exception as e:
            logger.error(f"Error syncing Gmail emails: {e}")
            raise

# Global complete email service instance
complete_email_service = CompleteEmailService()
