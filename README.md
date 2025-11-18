# QuMail Secure Email with Quantum Key Distribution

This project implements a secure email system featuring quantum key distribution (QKD) for enhanced security using cloud-hosted key management servers.

## 🚀 Quick Start (Recommended)

**Start the application in Cloud KM Mode (no local KME setup required):**

```powershell
.\START_CLOUD_MODE.ps1
```

This will:
1. ✅ Auto-create virtual environment (first run only)
2. ✅ Auto-install dependencies (first run only)
3. ✅ Start backend on http://localhost:8000
4. ✅ Start frontend on http://localhost:5173
5. ✅ Connect to cloud-hosted key management servers

**First run takes 2-3 minutes. Subsequent runs start in seconds!**

Open http://localhost:5173 in your browser and start sending quantum-encrypted emails!

📖 **See [QUICK_START.md](QUICK_START.md) for detailed instructions**

## System Architecture (Cloud KM Mode)

```
Frontend (React) → Backend (FastAPI) → Cloud KM Servers (Render)
                         ↓
                   Gmail API
```

The system uses:
- **Cloud KM Servers**: Render-hosted Universal KME servers (no local setup needed)
- **Backend Server**: FastAPI with quantum encryption integration  
- **Frontend Client**: React application for sending/receiving encrypted emails
- **Gmail Integration**: OAuth2 authentication and API for email delivery

## Requirements

- Python 3.12+
- Node.js 18+
- Gmail account
- Internet connection (for cloud KM servers)

## Configuration

1. Copy `qumail-backend/.env.example` to `qumail-backend/.env` (if not exists)
2. Add your Google OAuth credentials:
   ```
   GOOGLE_CLIENT_ID=your-client-id
   GOOGLE_CLIENT_SECRET=your-client-secret
   ```
3. Cloud KM is pre-configured - no additional setup needed!

## Legacy Mode (Local KME Servers)

**⚠️ For development/testing only - not recommended for regular use**

To run with local KME servers instead of cloud:

1. Set `USE_CLOUD_KM=false` in `qumail-backend/.env`
2. Start the full system with local KMEs:
   ```powershell
   .\START_COMPLETE_SYSTEM.ps1
   ```

This requires manual setup of the next-door-key-simulator and is more complex.

## System URLs

After starting the system, the following services will be available:

- **Frontend**: [http://localhost:3000](http://localhost:3000)
- **Backend API**: [http://localhost:8001](http://localhost:8001)
- **KME1 Debug Interface**: [http://localhost:18080](http://localhost:18080)
- **KME1 API**: https://localhost:13000
- **KME2 API**: https://localhost:14000

## Usage Instructions

1. Open the frontend URL ([http://localhost:3000](http://localhost:3000))
2. Log in with your credentials
3. Navigate to the Quantum Dashboard to view and manage quantum keys
4. When composing emails, the system will automatically check for available quantum keys for encryption
5. The system supports multiple encryption methods based on quantum key availability:
   - One-Time Pad (highest security, requires quantum keys)
   - Quantum-aided AES (high security, uses quantum randomness)
   - Post-quantum cryptography (fallback if quantum keys are unavailable)

## Testing the System

We've added several test scripts to help you verify the system is working correctly:

### Running Tests

1. **Run all tests** - Tests KME connections and all encryption levels:
   ```
   # Windows
   run_tests.bat
   
   # Linux/macOS
   ./run_tests.sh
   ```

2. **Test KME server connections**:
   ```
   python test_km_connections.py
   ```

3. **Test all encryption levels**:
   ```
   cd qumail-backend
   python test_all_encryption.py
   ```

4. **Test only post-quantum encryption**:
   ```
   cd qumail-backend
   python test_pqc.py
   ```

### Security Levels

The system implements four levels of security:

1. **Level 1 (OTP)**: Quantum One-Time Pad - unconditionally secure with quantum keys
2. **Level 2 (AES-256-GCM)**: AES with quantum-enhanced key derivation
3. **Level 3 (PQC)**: Post-Quantum Cryptography using Kyber1024 and Dilithium5
4. **Level 4 (RSA+AES)**: Hybrid RSA+AES for legacy compatibility

## Troubleshooting

If you encounter issues:

1. Check that all required ports are available (3000, 8001, 13000, 14000, 18080)
2. Ensure all dependencies are installed (Rust, Python, Node.js, liboqs optional)
3. Check the KME debug interface for quantum key status
4. If the KME servers fail to start, check that the raw key files are present in the specified directories
5. For Post-Quantum Cryptography, the system can work with or without the liboqs library

## Components in Detail

### QKD KME Server

The KME server implements the ETSI QKD standard, managing quantum keys between secure application entities (SAEs). It:
- Monitors directories for new quantum key files
- Establishes secure connections between KMEs
- Provides APIs for key status and retrieval
- Authenticates SAEs using SSL certificates

### Backend API

The backend provides:
- Email processing and storage
- Integration with the KME servers for quantum key retrieval
- Multiple encryption methods depending on key availability
- User authentication and management

### Frontend Client

The frontend provides:
- User authentication
- Email composition and viewing
- Quantum dashboard for key management
- Visual indicators of encryption status

## Quantum Security Features

The system implements multiple layers of quantum security:

1. **Quantum Key Distribution (QKD)**: Uses quantum physics to generate and distribute secure keys
2. **One-Time Pad Encryption**: When available, uses QKD keys for theoretically unbreakable encryption
3. **Quantum-Aided AES**: Uses quantum randomness to strengthen AES encryption
4. **Post-Quantum Cryptography**: Implements algorithms resistant to quantum computer attacks

## Contributing

Contributions to any component of the system are welcome. Please ensure you understand the ETSI QKD standard before making changes to the KME server components.

## License

This project is licensed under the terms provided in the LICENSE file of each component.