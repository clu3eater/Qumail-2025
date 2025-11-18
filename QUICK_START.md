# QuMail Quick Start Guide - Cloud KM Mode

## Prerequisites
- Python 3.12+
- Node.js 18+
- Gmail account with OAuth2 credentials

## One-Time Setup (First Run Only)

The startup script will automatically handle:
- ✅ Creating Python virtual environment
- ✅ Installing backend dependencies
- ✅ Installing frontend dependencies

**You only need Python and Node.js installed on your system.**

## Starting QuMail

Simply run:

```powershell
.\START_CLOUD_MODE.ps1
```

This will:
1. Check and create virtual environment (if needed)
2. Install dependencies (if needed)
3. Start backend on http://localhost:8000
4. Start frontend on http://localhost:5173

**First run may take 2-3 minutes to install dependencies. Subsequent runs start in seconds!**

## Accessing QuMail

Open your browser to:
- **Frontend Application**: http://localhost:5173
- **Backend API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

## Key Management Architecture

**Cloud KM Mode (Default)** - Recommended ✅
- Uses hosted Universal KME servers on Render
- No local key management services needed
- Sender KM: https://qumail-km-sender.onrender.com
- Receiver KM: https://qumail-km-receiver.onrender.com
- Automatic key synchronization
- Production-ready

**Local KM Mode** - For Development Only
- Requires manual setup of next-door-key-simulator
- Requires running KME1 (port 8010) and KME2 (port 8020)
- Not recommended for regular use
- To enable: Set `USE_CLOUD_KM=false` in `qumail-backend/.env`

## Stopping QuMail

Close the terminal windows, or run:

```powershell
Get-Process python,node,uvicorn | Stop-Process -Force
```

## Configuration

All configuration is in `qumail-backend/.env`:
- **Cloud KM Settings**: Already configured for Render-hosted servers
- **Google OAuth**: Add your client ID and secret
- **Database**: Uses SQLite by default (no setup needed)

## Troubleshooting

**Dependencies keep reinstalling?**
- They won't! Dependencies are installed once in `.venv` and reused.

**Backend won't start?**
- Check `qumail-backend/.env` has `USE_CLOUD_KM=true`
- Verify internet connection (needed for cloud KM)
- Check logs in `qumail-backend/qumail-backend.log`

**Frontend won't load?**
- Wait 30 seconds for Vite to compile
- Check if port 5173 is available
- Try refreshing browser

**Cloud KM not working?**
- Render servers may be sleeping (first request takes 30-60s)
- Check backend logs for connection errors
- Verify `.env` has correct CLOUD_KM_* URLs

## What's Removed

The following are **no longer needed** in cloud mode:
- ❌ Local KME1/KME2 setup
- ❌ next-door-key-simulator configuration
- ❌ Manual certificate generation
- ❌ Port 8010/8020 services
- ❌ Shared pool management
- ❌ Installing requirements manually

## Architecture Overview

```
┌─────────────────┐
│  Your Browser   │
│  localhost:5173 │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Frontend      │
│   (Vite/React)  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐      ┌──────────────────────┐
│   Backend       │◄────►│  Cloud KM (Render)   │
│   (FastAPI)     │      │  - Sender Server     │
│  localhost:8000 │      │  - Receiver Server   │
└─────────────────┘      └──────────────────────┘
         │
         ▼
┌─────────────────┐
│  Gmail API      │
│  (OAuth2)       │
└─────────────────┘
```

## Next Steps

1. Configure Google OAuth credentials in `.env`
2. Run `.\START_CLOUD_MODE.ps1`
3. Open http://localhost:5173
4. Sign in with Gmail
5. Send your first quantum-encrypted email!

## Support

- Check logs: `qumail-backend/qumail-backend.log`
- API Documentation: http://localhost:8000/docs
- Health Status: http://localhost:8000/health
