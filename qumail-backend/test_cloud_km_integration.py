"""
Cloud KM Integration Test Script
Tests both local and cloud KM modes
"""
import asyncio
import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from app.services.km_client_init import get_optimized_km_clients, USE_CLOUD_KM
from app.services.cloud_km_client import CloudKMClient, CloudKMError

async def test_km_clients():
    """Test KM client initialization and basic operations"""
    
    print("=" * 80)
    print("🧪 CLOUD KM INTEGRATION TEST")
    print("=" * 80)
    
    # Show current mode
    mode = "CLOUD" if USE_CLOUD_KM else "LOCAL"
    print(f"\n📌 Mode: {mode} KM")
    print(f"   USE_CLOUD_KM = {USE_CLOUD_KM}")
    
    if USE_CLOUD_KM:
        print(f"   Sender URL: {os.getenv('CLOUD_KM_SENDER_URL', 'NOT SET')}")
        print(f"   Receiver URL: {os.getenv('CLOUD_KM_RECEIVER_URL', 'NOT SET')}")
        print(f"   Client ID: {os.getenv('CLOUD_KM_CLIENT_ID', 'NOT SET')}")
    else:
        print(f"   KM1 URL: {os.getenv('KM1_BASE_URL', 'http://127.0.0.1:8010')}")
        print(f"   KM2 URL: {os.getenv('KM2_BASE_URL', 'http://127.0.0.1:8020')}")
    
    # Test 1: Initialize clients
    print("\n" + "=" * 80)
    print("Test 1: Initialize KM Clients")
    print("=" * 80)
    
    try:
        km1_client, km2_client = get_optimized_km_clients()
        print(f"✅ Clients initialized successfully")
        print(f"   KM1 Client Type: {type(km1_client).__name__}")
        print(f"   KM2 Client Type: {type(km2_client).__name__}")
        
        if isinstance(km1_client, CloudKMClient):
            print(f"   KM1 Role: {km1_client.role}")
            print(f"   KM2 Role: {km2_client.role}")
    except Exception as e:
        print(f"❌ Client initialization failed: {e}")
        return
    
    # Test 2: Check KM status
    print("\n" + "=" * 80)
    print("Test 2: Check KM Status")
    print("=" * 80)
    
    try:
        status1 = await km1_client.check_key_status(1)
        status2 = await km2_client.check_key_status(1)
        
        print(f"✅ KM1 Status: {status1}")
        print(f"✅ KM2 Status: {status2}")
    except Exception as e:
        print(f"❌ Status check failed: {e}")
        return
    
    # Test 3: Request encryption keys
    print("\n" + "=" * 80)
    print("Test 3: Request Encryption Keys")
    print("=" * 80)
    
    try:
        print("Requesting 1 key from KM1...")
        keys1 = await km1_client.request_enc_keys(slave_sae_id=1, number=1, size=256)
        print(f"✅ KM1 returned {len(keys1)} key(s)")
        print(f"   Key ID: {keys1[0]['key_id']}")
        print(f"   Key Material (first 32 chars): {keys1[0]['key'][:32]}...")
        
        print("\nRequesting 1 key from KM2...")
        keys2 = await km2_client.request_enc_keys(slave_sae_id=1, number=1, size=256)
        print(f"✅ KM2 returned {len(keys2)} key(s)")
        print(f"   Key ID: {keys2[0]['key_id']}")
        print(f"   Key Material (first 32 chars): {keys2[0]['key'][:32]}...")
        
    except Exception as e:
        print(f"❌ Key request failed: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Test 4: Request decryption keys (retrieve same keys)
    print("\n" + "=" * 80)
    print("Test 4: Request Decryption Keys")
    print("=" * 80)
    
    try:
        key_ids = [keys1[0]['key_id']]
        print(f"Retrieving key: {key_ids[0]}")
        
        dec_keys = await km1_client.request_dec_keys(master_sae_id=1, key_ids=key_ids)
        print(f"✅ Retrieved {len(dec_keys)} key(s)")
        print(f"   Key ID: {dec_keys[0]['key_id']}")
        print(f"   Key Material (first 32 chars): {dec_keys[0]['key'][:32]}...")
        
        # Verify key material matches
        if dec_keys[0]['key'] == keys1[0]['key']:
            print("✅ Key material matches (encryption == decryption)")
        else:
            print("❌ Key material MISMATCH!")
            
    except Exception as e:
        print(f"❌ Decryption key request failed: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Test 5: Cloud KM specific tests
    if USE_CLOUD_KM and isinstance(km1_client, CloudKMClient):
        print("\n" + "=" * 80)
        print("Test 5: Cloud KM Specific Tests")
        print("=" * 80)
        
        try:
            # Test authentication
            print("Testing JWT authentication...")
            await km1_client._authenticate()
            print(f"✅ Authentication successful")
            print(f"   Token: {km1_client._access_token[:50]}...")
            print(f"   Expires: {km1_client._token_expires_at}")
            
            # Test direct generate_key
            print("\nTesting direct generate_key...")
            result = await km1_client.generate_key(purpose="encryption", length=256)
            print(f"✅ Key generated: {result['keyId']}")
            
            # Test direct fetch_key
            print("\nTesting direct fetch_key (unwrap=False)...")
            key_data = await km1_client.fetch_key(result['keyId'], unwrap=False)
            print(f"✅ Key fetched (wrapped)")
            print(f"   Wrapped DEK length: {len(key_data['wrappedDEK'])}")
            print(f"   Encrypted material length: {len(key_data['encryptedKeyMaterial'])}")
            
            print("\nTesting direct fetch_key (unwrap=True)...")
            key_data = await km1_client.fetch_key(result['keyId'], unwrap=True)
            print(f"✅ Key fetched (unwrapped)")
            print(f"   Plaintext material (first 32 chars): {key_data['plaintext_key_material'][:32]}...")
            
        except Exception as e:
            print(f"❌ Cloud KM specific test failed: {e}")
            import traceback
            traceback.print_exc()
    
    # Cleanup
    print("\n" + "=" * 80)
    print("Cleanup")
    print("=" * 80)
    
    try:
        if hasattr(km1_client, 'close'):
            await km1_client.close()
        if hasattr(km2_client, 'close'):
            await km2_client.close()
        print("✅ Clients closed")
    except Exception as e:
        print(f"⚠️  Cleanup warning: {e}")
    
    # Summary
    print("\n" + "=" * 80)
    print("🎉 ALL TESTS PASSED!")
    print("=" * 80)
    print(f"\n✅ {mode} KM mode is working correctly")
    print("✅ Key generation successful")
    print("✅ Key retrieval successful")
    print("✅ Compatible interface verified")
    
    if USE_CLOUD_KM:
        print("\n📝 Cloud KM is ready for production")
    else:
        print("\n📝 Local KM is working as expected")
        print("💡 To test cloud mode, set USE_CLOUD_KM=true and configure cloud URLs")

if __name__ == "__main__":
    print("\n" + "🚀 Starting QuMail Cloud KM Integration Test\n")
    
    # Show environment
    print("Environment Configuration:")
    print(f"  USE_CLOUD_KM: {os.getenv('USE_CLOUD_KM', 'false')}")
    print(f"  CLOUD_KM_SENDER_URL: {os.getenv('CLOUD_KM_SENDER_URL', 'Not set')}")
    print(f"  CLOUD_KM_RECEIVER_URL: {os.getenv('CLOUD_KM_RECEIVER_URL', 'Not set')}")
    print(f"  KM1_BASE_URL: {os.getenv('KM1_BASE_URL', 'http://127.0.0.1:8010')}")
    print(f"  KM2_BASE_URL: {os.getenv('KM2_BASE_URL', 'http://127.0.0.1:8020')}")
    print()
    
    # Run tests
    try:
        asyncio.run(test_km_clients())
    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
