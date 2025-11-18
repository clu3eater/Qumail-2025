import logging
import secrets
import base64
from typing import Dict, Any
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding as asym_padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.backends import default_backend

try:
    # Try relative imports first (works at runtime)
    from ..km_client_init import get_optimized_km_clients
    from ..exceptions import Level4SecurityError, InsufficientKeysError
except ImportError:
    # Fall back to absolute imports (helps Pylance/IDE)
    from app.services.km_client_init import get_optimized_km_clients
    from app.services.exceptions import Level4SecurityError, InsufficientKeysError

logger = logging.getLogger(__name__)

async def encrypt_rsa(content: str, user_email: str) -> Dict[str, Any]:
    """Level 4: No encryption - plain text email sent directly to Gmail"""
    try:
        flow_id = secrets.token_hex(16)
        
        logger.info(f"Level 4: Sending email as plain text (no encryption) for flow {flow_id}")
        
        # Return content unencrypted - will be sent as-is to Gmail
        return {
            "encrypted_content": content,  # Plain text, not encrypted
            "algorithm": "NONE",
            "signature": "",
            "metadata": {
                "flow_id": flow_id,
                "security_level": 4,
                "encryption_enabled": False,
                "description": "Plain text email - no encryption applied"
            }
        }
        
    except Exception as e:
        logger.error(f"Level 4 RSA encryption failed: {e}")
        raise Level4SecurityError(f"RSA encryption failed: {e}")

async def decrypt_rsa(encrypted_content: str, user_email: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
    """Level 4: No decryption - content is already plain text"""
    try:
        flow_id = metadata.get("flow_id")
        
        logger.info(f"Level 4: Reading plain text email (no decryption) for flow {flow_id}")
        
        # Return content as-is (it's already plain text)
        return {
            "decrypted_content": encrypted_content,
            "verification_status": "no_encryption",
            "metadata": {
                "flow_id": flow_id,
                "security_level": 4,
                "algorithm": "NONE",
                "encryption_enabled": False
            }
        }
        
    except Exception as e:
        logger.error(f"Level 4 RSA decryption failed: {e}")
        raise Level4SecurityError(f"RSA decryption failed: {e}")

# Aliases for backward compatibility
async def encrypt_rsa_hybrid(content: str, user_email: str) -> Dict[str, Any]:
    """Alias for encrypt_rsa function"""
    logger.info("Level 4 RSA-Hybrid encryption called")
    return await encrypt_rsa(content, user_email)

async def decrypt_rsa_hybrid(encrypted_content: str, user_email: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
    """Alias for decrypt_rsa function"""
    logger.info("Level 4 RSA-Hybrid decryption called")
    return await decrypt_rsa(encrypted_content, user_email, metadata)
