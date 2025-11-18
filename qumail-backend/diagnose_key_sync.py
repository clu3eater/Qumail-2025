"""Diagnostic script to check quantum key synchronization between KM1 and KM2"""
import requests
import json

print("="*80)
print("QUANTUM KEY SYNCHRONIZATION DIAGNOSTIC")
print("="*80)
print()

# Check KME1 status
print("Checking KME1 (port 8010)...")
try:
    r1 = requests.get("http://127.0.0.1:8010/api/v1/kme/status")
    km1_status = r1.json()
    print(f"✅ KME1 Status: {json.dumps(km1_status, indent=2)}")
    km1_sae = km1_status['SAE_ID']
except Exception as e:
    print(f"❌ Failed to get KME1 status: {e}")
    km1_sae = None

print()

# Check KME2 status
print("Checking KME2 (port 8020)...")
try:
    r2 = requests.get("http://127.0.0.1:8020/api/v1/kme/status")
    km2_status = r2.json()
    print(f"✅ KME2 Status: {json.dumps(km2_status, indent=2)}")
    km2_sae = km2_status['SAE_ID']
except Exception as e:
    print(f"❌ Failed to get KME2 status: {e}")
    km2_sae = None

print()
print("="*80)

if km1_sae and km2_sae:
    print(f"KM1 SAE ID: {km1_sae}")
    print(f"KM2 SAE ID: {km2_sae}")
    print()
    
    # Check key availability on KM1 for KM2
    print(f"Checking KM1 keys for slave SAE {km2_sae}...")
    try:
        r = requests.get(f"http://127.0.0.1:8010/api/v1/keys/{km2_sae}/status")
        if r.status_code == 200:
            status = r.json()
            print(f"✅ KM1 has {status.get('stored_key_count', 0)} keys available for {km2_sae}")
        else:
            print(f"❌ KM1 returned status {r.status_code}")
    except Exception as e:
        print(f"❌ Failed: {e}")
    
    print()
    
    # Check key availability on KM2 for KM1
    print(f"Checking KM2 keys for master SAE {km1_sae}...")
    try:
        r = requests.get(f"http://127.0.0.1:8020/api/v1/keys/{km1_sae}/status")
        if r.status_code == 200:
            status = r.json()
            print(f"✅ KM2 has {status.get('stored_key_count', 0)} keys available for {km1_sae}")
        else:
            print(f"❌ KM2 returned status {r.status_code}")
    except Exception as e:
        print(f"❌ Failed: {e}")

print()
print("="*80)
print("RECOMMENDATION:")
print("- If broadcast is working, KM2 should have keys stored for the KM1->KM2 direction")
print("- Check KME logs for [BROADCAST] and [KEY EXCHANGE] messages")
print("- Verify that keys are being stored with the correct SAE pair")
print("="*80)
