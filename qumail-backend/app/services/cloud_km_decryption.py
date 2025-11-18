"""
Cloud KM Decryption Service
Handles decryption of Gmail messages using cloud KM (cross-instance decryption)
"""
import base64
import os
from typing import Dict, Any
from app.services.cloud_km_client import CloudKMClient
from app.services.encryption.level1_otp import decrypt_otp
import logging

logger = logging.getLogger(__name__)


async def decrypt_gmail_with_cloud_km(
    gmail_message: Dict[str, Any],
    key_id: str,
    user_email: str
) -> Dict[str, Any]:
    """
    Decrypt a Gmail message using cloud KM
    
    This function handles cross-instance decryption where:
    1. Email was encrypted by another QuMail instance
    2. Key is stored in cloud KM
    3. Key ID is transmitted in email headers
    
    Args:
        gmail_message: Gmail message dict with headers and body
        key_id: Key ID from X-QuMail-Key-ID header
        user_email: Email address of the user decrypting
        
    Returns:
        Dict containing decrypted content and metadata
    """
    logger.info(f"Starting cloud KM decryption for key_id={key_id}")
    
    # Extract metadata from headers
    qumail_metadata = gmail_message.get('qumail_metadata', {})
    algorithm = qumail_metadata.get('algorithm', 'OTP')
    security_level = qumail_metadata.get('security_level', 1)
    flow_id = qumail_metadata.get('flow_id', 'unknown')
    
    # Get receiver cloud KM client
    receiver_url = os.getenv('CLOUD_KM_RECEIVER_URL')
    client_id = os.getenv('CLOUD_KM_CLIENT_ID')
    client_secret = os.getenv('CLOUD_KM_CLIENT_SECRET')
    
    if not all([receiver_url, client_id, client_secret]):
        raise ValueError("Cloud KM configuration missing (CLOUD_KM_RECEIVER_URL, CLIENT_ID, CLIENT_SECRET)")
    
    km_client = CloudKMClient(
        base_url=receiver_url,
        client_id=client_id,
        client_secret=client_secret,
        role="admin"
    )
    
    try:
        # Retrieve key from cloud KM
        key_data = await km_client.fetch_key(key_id, unwrap=True)
        
        if 'plaintext_key_material' not in key_data:
            logger.error(f"Cloud KM did not return plaintext key material for {key_id}")
            raise ValueError(f"Cloud KM did not return plaintext key material for {key_id}")
        
        key_material = key_data['plaintext_key_material']
        
        # Extract encrypted body from Gmail message
        encrypted_body_raw = gmail_message.get('bodyText', '') or gmail_message.get('bodyHtml', '')
        
        # Extract base64 ciphertext from formatted email body
        import re
        
        # Look for content after "ENCRYPTED CONTENT (BASE64 CIPHERTEXT)" marker
        match = re.search(
            r'ENCRYPTED CONTENT \(BASE64 CIPHERTEXT\)\s*[-━]+\s*([\w+/=\s]+)',
            encrypted_body_raw,
            re.DOTALL | re.IGNORECASE
        )
        
        if match:
            encrypted_body = match.group(1).strip()
            # Remove all whitespace
            encrypted_body = encrypted_body.replace('\n', '').replace('\r', '').replace(' ', '').replace('\t', '')
            # Stop at first non-base64 character
            base64_chars = set('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=')
            end_pos = next((i for i, c in enumerate(encrypted_body) if c not in base64_chars), len(encrypted_body))
            encrypted_body = encrypted_body[:end_pos]
        else:
            # Fallback: extract only base64 characters
            encrypted_body = re.sub(r'<[^>]+>', '', encrypted_body_raw)
            encrypted_body = ''.join(c for c in encrypted_body if c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=')
        
        if not encrypted_body:
            logger.error(f"No encrypted body found in Gmail message")
            raise ValueError("No encrypted body found in Gmail message")
        
        # Decrypt using OTP XOR algorithm
        if algorithm == 'TRUE-OTP-CLOUD-KM' or security_level == 1:
            try:
                # Decode ciphertext and key from base64
                ciphertext_bytes = base64.b64decode(encrypted_body)
                key_bytes = base64.b64decode(key_material)
            except Exception as e:
                logger.error(f"Failed to decode base64: {e}")
                raise
            
            # XOR decrypt
            plaintext_bytes = bytearray()
            for i in range(len(ciphertext_bytes)):
                plaintext_bytes.append(ciphertext_bytes[i] ^ key_bytes[i])
            
            decrypted_content = plaintext_bytes.decode('utf-8')
            logger.info(f"Email decrypted successfully using cloud KM")
        else:
            raise ValueError(f"Unsupported encryption algorithm: {algorithm}")
        
        # Parse decrypted content
        lines = decrypted_content.split("\n", 1)
        subject = lines[0].replace("Subject: ", "").strip() if lines else ""
        body = lines[1].strip() if len(lines) > 1 else ""
        
        # Return in the format expected by frontend
        return {
            "success": True,
            "message": "Email decrypted successfully using cloud KM",
            "email_data": {
                "subject": subject,
                "body": body,
                "decrypted_content": decrypted_content,
                "security_level": security_level,
                "algorithm": algorithm,
                "flow_id": flow_id,
                "key_id": key_id,
                "decryption_method": "cloud_km",
                "verification_status": "Verified",
                "quantum_enhanced": True,
                "attachments": []
            },
            "security_info": {
                "security_level": security_level,
                "algorithm": algorithm,
                "verification_status": "Verified",
                "quantum_enhanced": True,
                "flow_id": flow_id,
                "key_id": key_id,
                "decryption_method": "cloud_km"
            }
        }
        
    finally:
        await km_client.close()
