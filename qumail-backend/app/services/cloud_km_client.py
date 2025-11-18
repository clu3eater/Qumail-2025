"""
Cloud Key Management Client
Replaces local KM logic with cloud-based Universal KME API calls
"""
import os
import base64
import logging
import httpx
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class CloudKMError(Exception):
    """Base exception for Cloud KM errors"""
    pass

class CloudKMConnectionError(CloudKMError):
    """Raised when cloud KM server is unreachable"""
    pass

class CloudKMAuthenticationError(CloudKMError):
    """Raised when authentication fails"""
    pass

class CloudKMInsufficientKeysError(CloudKMError):
    """Raised when key generation/retrieval fails"""
    pass


class CloudKMClient:
    """
    Cloud-based Key Management Client
    Compatible interface with OptimizedKMClient for seamless migration
    
    Connects to Universal KME deployed on Render
    Uses OAuth2 client credentials flow for authentication
    """
    
    def __init__(
        self,
        base_url: str,
        client_id: str,
        client_secret: str,
        role: str = "sender",  # "sender" or "receiver"
        sae_id: Optional[str] = None,
        timeout: float = 30.0
    ):
        """
        Initialize Cloud KM client
        
        Args:
            base_url: Base URL of cloud KM server (e.g., https://km-sender.onrender.com)
            client_id: OAuth2 client ID
            client_secret: OAuth2 client secret
            role: "sender" or "receiver"
            sae_id: SAE identifier (for compatibility, not used in cloud)
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip('/')
        self.client_id = client_id
        self.client_secret = client_secret
        self.role = role
        self.sae_id = sae_id  # Store for compatibility but not used
        self.timeout = timeout
        
        # Token management
        self._access_token: Optional[str] = None
        self._token_expires_at: Optional[datetime] = None
        
        # HTTP client
        self._client: Optional[httpx.AsyncClient] = None
        
        logger.info(f"Initialized CloudKMClient for {role} at {base_url}")
    
    async def _get_http_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client"""
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout),
                follow_redirects=True
            )
        return self._client
    
    async def _ensure_authenticated(self):
        """Ensure we have a valid access token"""
        now = datetime.utcnow()
        
        # Check if token is still valid (with 5 minute buffer)
        if self._access_token and self._token_expires_at:
            if now < (self._token_expires_at - timedelta(minutes=5)):
                return
        
        # Get new token
        await self._authenticate()
    
    async def _authenticate(self):
        """Authenticate with cloud KM server and get JWT token"""
        try:
            client = await self._get_http_client()
            
            url = f"{self.base_url}/auth/token"
            payload = {
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "role": self.role
            }
            
            logger.info(f"Authenticating with cloud KM as {self.role}...")
            
            response = await client.post(url, json=payload)
            
            if response.status_code != 200:
                error_detail = response.text
                logger.error(f"Authentication failed: {response.status_code} - {error_detail}")
                raise CloudKMAuthenticationError(f"Authentication failed: {error_detail}")
            
            data = response.json()
            self._access_token = data["access_token"]
            expires_in = data.get("expires_in", 3600)
            self._token_expires_at = datetime.utcnow() + timedelta(seconds=expires_in)
            
            logger.info(f"Successfully authenticated with cloud KM (expires in {expires_in}s)")
            
        except httpx.RequestError as e:
            logger.error(f"Cloud KM connection error during auth: {e}")
            raise CloudKMConnectionError(f"Failed to connect to cloud KM: {e}")
        except Exception as e:
            logger.error(f"Cloud KM authentication error: {e}")
            raise CloudKMAuthenticationError(f"Authentication failed: {e}")
    
    async def generate_key(self, purpose: str = "encryption", length: int = 256) -> Dict[str, Any]:
        """
        Generate new key material via cloud KM
        
        Args:
            purpose: Key purpose (e.g., "encryption", "otp", "session")
            length: Key length in bits
            
        Returns:
            Dict with keyId and metadata
        """
        try:
            await self._ensure_authenticated()
            client = await self._get_http_client()
            
            url = f"{self.base_url}/km/generate"
            headers = {"Authorization": f"Bearer {self._access_token}"}
            payload = {
                "purpose": purpose,
                "length": length
            }
            
            logger.debug(f"Generating key: purpose={purpose}, length={length}")
            
            response = await client.post(url, json=payload, headers=headers)
            
            if response.status_code != 200:
                error_detail = response.text
                logger.error(f"Key generation failed: {response.status_code} - {error_detail}")
                raise CloudKMInsufficientKeysError(f"Key generation failed: {error_detail}")
            
            data = response.json()
            logger.info(f"Generated key: {data['keyId']}")
            
            return data
            
        except httpx.RequestError as e:
            logger.error(f"Cloud KM connection error during generate: {e}")
            raise CloudKMConnectionError(f"Failed to connect to cloud KM: {e}")
        except CloudKMError:
            raise
        except Exception as e:
            logger.error(f"Unexpected error generating key: {e}")
            raise CloudKMError(f"Key generation failed: {e}")
    
    async def fetch_key(self, key_id: str, unwrap: bool = True) -> Dict[str, Any]:
        """
        Fetch key material by keyId
        
        Args:
            key_id: Key identifier
            unwrap: If True, returns plaintext key material (requires unwrap scope)
            
        Returns:
            Dict with key material (plaintext if unwrap=True)
        """
        try:
            await self._ensure_authenticated()
            client = await self._get_http_client()
            
            url = f"{self.base_url}/km/{key_id}"
            if unwrap:
                url += "?unwrap=true"
            
            headers = {"Authorization": f"Bearer {self._access_token}"}
            
            logger.debug(f"Fetching key: {key_id} (unwrap={unwrap})")
            
            response = await client.get(url, headers=headers)
            
            if response.status_code == 404:
                raise CloudKMInsufficientKeysError(f"Key not found: {key_id}")
            elif response.status_code != 200:
                error_detail = response.text
                logger.error(f"Key fetch failed: {response.status_code} - {error_detail}")
                raise CloudKMInsufficientKeysError(f"Key fetch failed: {error_detail}")
            
            data = response.json()
            logger.debug(f"Fetched key: {key_id}")
            
            return data
            
        except httpx.RequestError as e:
            logger.error(f"Cloud KM connection error during fetch: {e}")
            raise CloudKMConnectionError(f"Failed to connect to cloud KM: {e}")
        except CloudKMError:
            raise
        except Exception as e:
            logger.error(f"Unexpected error fetching key: {e}")
            raise CloudKMError(f"Key fetch failed: {e}")
    
    # ===== Compatibility Methods for OptimizedKMClient Interface =====
    
    async def request_enc_keys(self, slave_sae_id: int, number: int = 1, size: int = 256) -> List[Dict[str, Any]]:
        """
        Request encryption keys (compatible with OptimizedKMClient interface)
        
        Args:
            slave_sae_id: Target SAE ID (not used in cloud, for compatibility)
            number: Number of keys to request
            size: Key size in bits
            
        Returns:
            List of key objects with 'key_id' and 'key' (base64)
        """
        keys = []
        
        for i in range(number):
            try:
                # Generate key via cloud (use "otp" purpose for encryption keys)
                result = await self.generate_key(purpose="otp", length=size)
                key_id = result["keyId"]
                
                # Fetch plaintext key material
                key_data = await self.fetch_key(key_id, unwrap=True)
                plaintext_key_b64 = key_data.get("plaintext_key_material")
                
                if not plaintext_key_b64:
                    raise CloudKMInsufficientKeysError("Key material not available")
                
                keys.append({
                    "key_id": key_id,
                    "key": plaintext_key_b64
                })
                
            except Exception as e:
                logger.error(f"Failed to get encryption key {i+1}/{number}: {e}")
                raise
        
        logger.info(f"Retrieved {len(keys)} encryption keys from cloud KM")
        return keys
    
    async def request_dec_keys(self, master_sae_id: int, key_ids: List[str]) -> List[Dict[str, Any]]:
        """
        Request decryption keys (compatible with OptimizedKMClient interface)
        
        Args:
            master_sae_id: Master SAE ID (not used in cloud, for compatibility)
            key_ids: List of key IDs to fetch
            
        Returns:
            List of key objects with 'key_id' and 'key' (base64)
        """
        keys = []
        
        for key_id in key_ids:
            try:
                # Fetch plaintext key material
                key_data = await self.fetch_key(key_id, unwrap=True)
                plaintext_key_b64 = key_data.get("plaintext_key_material")
                
                if not plaintext_key_b64:
                    raise CloudKMInsufficientKeysError(f"Key material not available for {key_id}")
                
                keys.append({
                    "key_id": key_id,
                    "key": plaintext_key_b64
                })
                
            except Exception as e:
                logger.error(f"Failed to get decryption key {key_id}: {e}")
                raise
        
        logger.info(f"Retrieved {len(keys)} decryption keys from cloud KM")
        return keys
    
    async def check_key_status(self, slave_sae_id: int) -> Dict[str, Any]:
        """
        Check key status (compatible with OptimizedKMClient interface)
        
        For cloud KM, we always return success as key generation is on-demand
        
        Returns:
            Status dict with stored_key_count
        """
        # Cloud KM generates keys on-demand, so always report availability
        return {
            "stored_key_count": 1000,  # Indicate plenty of keys available
            "status": "ready"
        }
    
    async def close(self):
        """Close HTTP client"""
        if self._client:
            await self._client.aclose()
            self._client = None
        logger.info("Cloud KM client closed")


# ===== Factory Functions =====

def create_cloud_km_clients() -> tuple[CloudKMClient, CloudKMClient]:
    """
    Create cloud KM clients for sender and receiver
    
    Uses environment variables:
    - CLOUD_KM_SENDER_URL
    - CLOUD_KM_RECEIVER_URL
    - CLOUD_KM_CLIENT_ID
    - CLOUD_KM_CLIENT_SECRET
    
    Returns:
        Tuple of (sender_client, receiver_client)
    """
    sender_url = os.getenv("CLOUD_KM_SENDER_URL")
    receiver_url = os.getenv("CLOUD_KM_RECEIVER_URL")
    client_id = os.getenv("CLOUD_KM_CLIENT_ID")
    client_secret = os.getenv("CLOUD_KM_CLIENT_SECRET")
    
    if not all([sender_url, receiver_url, client_id, client_secret]):
        raise CloudKMError(
            "Missing cloud KM environment variables: "
            "CLOUD_KM_SENDER_URL, CLOUD_KM_RECEIVER_URL, "
            "CLOUD_KM_CLIENT_ID, CLOUD_KM_CLIENT_SECRET"
        )
    
    # Use "admin" role to get all scopes (generate, read, unwrap, delete)
    sender_client = CloudKMClient(
        base_url=sender_url,
        client_id=client_id,
        client_secret=client_secret,
        role="admin",  # Changed from "sender" to get unwrap scope
        sae_id="cloud-sender"
    )
    
    receiver_client = CloudKMClient(
        base_url=receiver_url,
        client_id=client_id,
        client_secret=client_secret,
        role="admin",  # Changed from "receiver" to get unwrap scope
        sae_id="cloud-receiver"
    )
    
    return sender_client, receiver_client
