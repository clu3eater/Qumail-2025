"""
Module for initializing global instances of KM clients
Supports both local (Next Door Key Simulator) and cloud (Universal KME) backends
"""

from .optimized_km_client import OptimizedKMClient
from .cloud_km_client import CloudKMClient, create_cloud_km_clients, CloudKMError
from pathlib import Path
import os
import logging

logger = logging.getLogger(__name__)

# Global clients
_km1_client = None
_km2_client = None

# Configuration flag
USE_CLOUD_KM = os.getenv("USE_CLOUD_KM", "false").lower() == "true"

def create_optimized_km_clients():
    """Create optimized KM clients for QuMail-KMS with SSL/TLS or HTTP"""
    
    # Get URLs from environment variables - Updated for Next Door Key Simulator ports 8010/8020
    km1_base_url = os.getenv("KM1_BASE_URL", "http://127.0.0.1:8010")
    km2_base_url = os.getenv("KM2_BASE_URL", "http://127.0.0.1:8020")
    
    # Base directory for the project
    base_dir = Path(__file__).parent.parent.parent.parent
    cert_dir = base_dir / "next-door-key-simulator" / "certs"
    
    # Determine if we need SSL certificates based on URL scheme
    km1_is_https = km1_base_url.startswith('https')
    km2_is_https = km2_base_url.startswith('https')
    
    # KME 1 configuration (SAE 1)
    km1_client = OptimizedKMClient(
        base_url=km1_base_url,
        sae_id="25840139-0dd4-49ae-ba1e-b86731601803",
        client_cert_path=str(cert_dir / "sae-1.crt.pem") if km1_is_https else None,
        client_key_path=str(cert_dir / "sae-1.key.pem") if km1_is_https else None,
        ca_cert_path=str(cert_dir / "ca.crt.pem") if km1_is_https else None
    )
    
    # KME 2 configuration (SAE 2)
    km2_client = OptimizedKMClient(
        base_url=km2_base_url,
        sae_id="c565d5aa-8670-4446-8471-b0e53e315d2a",
        client_cert_path=str(cert_dir / "sae-2.crt.pem") if km2_is_https else None,
        client_key_path=str(cert_dir / "sae-2.key.pem") if km2_is_https else None,
        ca_cert_path=str(cert_dir / "ca.crt.pem") if km2_is_https else None
    )
    
    return km1_client, km2_client

def use_optimized_km_clients():
    """
    Initialize KM clients based on USE_CLOUD_KM environment variable
    
    If USE_CLOUD_KM=true:
        Uses Cloud KM clients connected to Render-hosted Universal KME
    Else:
        Uses local OptimizedKMClient for Next Door Key Simulator
    
    Returns:
        Tuple of (km1_client, km2_client)
    """
    global _km1_client, _km2_client
    
    if USE_CLOUD_KM:
        logger.info("=" * 80)
        logger.info("CLOUD KM MODE ENABLED")
        logger.info("Using Universal KME on Render instead of local Key Simulator")
        logger.info("=" * 80)
        
        try:
            km1, km2 = create_cloud_km_clients()
            logger.info(f"Cloud KM clients initialized successfully")
            logger.info(f"   Sender: {os.getenv('CLOUD_KM_SENDER_URL')}")
            logger.info(f"   Receiver: {os.getenv('CLOUD_KM_RECEIVER_URL')}")
        except CloudKMError as e:
            logger.error(f"Failed to initialize cloud KM clients: {e}")
            logger.error("Cloud KM is required. Please check your CLOUD_KM_* environment variables.")
            raise
    else:
        logger.warning("=" * 80)
        logger.warning("LOCAL KM MODE - Not Recommended for Production")
        logger.warning("Using Next Door Key Simulator on ports 8010/8020")
        logger.warning("Please ensure KME services are running on ports 8010 and 8020")
        logger.warning("=" * 80)
        km1, km2 = create_optimized_km_clients()
    
    # Store them in module-level variables
    _km1_client = km1
    _km2_client = km2
    
    # Also update the original km_client module for backward compatibility
    try:
        from . import km_client
        km_client.km1_client = km1
        km_client.km2_client = km2
    except ImportError:
        pass  # Optional dependency
    
    return km1, km2

def get_optimized_km_clients():
    """
    Get the optimized KM clients for Next Door Key Simulator.
    If they haven't been initialized yet, initialize them with default values.
    
    Returns:
        Tuple of (km1_client, km2_client)
    """
    global _km1_client, _km2_client
    
    if _km1_client is None or _km2_client is None:
        return use_optimized_km_clients()
    
    return _km1_client, _km2_client
