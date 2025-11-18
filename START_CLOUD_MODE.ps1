# QuMail Cloud KM Mode Startup Script
# Starts only Backend + Frontend (uses cloud-hosted KM servers on Render)

Write-Host "`n========================================================================================================" -ForegroundColor Cyan
Write-Host "QuMail Secure Email - Cloud KM Mode" -ForegroundColor Cyan
Write-Host "Starting: Backend + Frontend (Cloud KM on Render)" -ForegroundColor Cyan
Write-Host "========================================================================================================`n" -ForegroundColor Cyan

$SCRIPT_DIR = Split-Path -Parent $MyInvocation.MyCommand.Path
$BACKEND_DIR = Join-Path $SCRIPT_DIR "qumail-backend"
$FRONTEND_DIR = Join-Path $SCRIPT_DIR "qumail-frontend"

# Track PIDs
$PIDS = @{}

# Function to start process in new window
function Start-ServiceWindow {
    param(
        [string]$Title,
        [string]$Command,
        [string]$WorkDir,
        [string]$Color = "Green"
    )
    
    Write-Host "[$Title] Starting..." -ForegroundColor $Color
    
    $proc = Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$WorkDir'; `$host.UI.RawUI.WindowTitle='$Title'; Write-Host '$Title Started' -ForegroundColor $Color; $Command" -PassThru
    
    if ($proc) {
        Write-Host "  [OK] Started (PID: $($proc.Id))" -ForegroundColor Green
        return $proc.Id
    }
    else {
        Write-Host "  [FAIL] Failed to start" -ForegroundColor Red
        return $null
    }
}

# Function to check if service is responding
function Test-ServiceHealth {
    param(
        [string]$Url,
        [int]$MaxRetries = 10,
        [int]$DelaySeconds = 2
    )
    
    for ($i = 1; $i -le $MaxRetries; $i++) {
        try {
            Invoke-RestMethod -Uri $Url -Method Get -TimeoutSec 3 -ErrorAction Stop | Out-Null
            return $true
        }
        catch {
            if ($i -eq $MaxRetries) {
                return $false
            }
            Start-Sleep -Seconds $DelaySeconds
        }
    }
    return $false
}

# Check if venv exists, if not create it
$VENV_DIR = Join-Path $SCRIPT_DIR ".venv"
if (-not (Test-Path $VENV_DIR)) {
    Write-Host "`n[SETUP] Virtual environment not found. Creating..." -ForegroundColor Yellow
    python -m venv $VENV_DIR
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  [FAIL] Failed to create virtual environment" -ForegroundColor Red
        exit 1
    }
    Write-Host "  [OK] Virtual environment created" -ForegroundColor Green
    
    # Install requirements
    Write-Host "`n[SETUP] Installing backend requirements..." -ForegroundColor Yellow
    & "$VENV_DIR\Scripts\python.exe" -m pip install --upgrade pip | Out-Null
    & "$VENV_DIR\Scripts\python.exe" -m pip install -r "$BACKEND_DIR\requirements.txt"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  [FAIL] Failed to install backend requirements" -ForegroundColor Red
        exit 1
    }
    Write-Host "  [OK] Backend requirements installed" -ForegroundColor Green
}

# Check if frontend node_modules exists
$NODE_MODULES = Join-Path $FRONTEND_DIR "node_modules"
if (-not (Test-Path $NODE_MODULES)) {
    Write-Host "`n[SETUP] Frontend dependencies not found. Installing..." -ForegroundColor Yellow
    Push-Location $FRONTEND_DIR
    npm install
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Write-Host "  [FAIL] Failed to install frontend dependencies" -ForegroundColor Red
        exit 1
    }
    Pop-Location
    Write-Host "  [OK] Frontend dependencies installed" -ForegroundColor Green
}

# Step 1: Kill existing processes
Write-Host "`n[STEP 1/3] Cleaning up existing processes..." -ForegroundColor Yellow
try {
    Get-Process python, node, uvicorn -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Write-Host "  [OK] Cleaned up" -ForegroundColor Green
}
catch {
    Write-Host "  [INFO] No processes to clean" -ForegroundColor Gray
}
Start-Sleep -Seconds 2

# Step 2: Start Backend (FastAPI)
Write-Host "`n[STEP 2/3] Starting Backend (Port 8000)..." -ForegroundColor Yellow
Write-Host "  [INFO] Using Cloud KM Servers on Render" -ForegroundColor Cyan
$BACKEND_PID = Start-ServiceWindow -Title "QuMail Backend (Port 8000)" -Command "& '$VENV_DIR\Scripts\Activate.ps1'; uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --log-level info" -WorkDir $BACKEND_DIR -Color "Blue"

if ($BACKEND_PID) {
    $PIDS["Backend"] = $BACKEND_PID
    Write-Host "  Waiting for backend to be ready..." -ForegroundColor Gray
    if (Test-ServiceHealth -Url "http://localhost:8000/health" -MaxRetries 20) {
        Write-Host "  [OK] Backend Ready!" -ForegroundColor Green
        
        # Check Cloud KM connectivity
        try {
            $health = Invoke-RestMethod -Uri "http://localhost:8000/api/v1/quantum/health" -TimeoutSec 5
            Write-Host "    - Cloud KM Status: Connected" -ForegroundColor Green
        }
        catch {
            Write-Host "    [WARN] Could not verify Cloud KM status" -ForegroundColor Yellow
        }
    }
    else {
        Write-Host "  [FAIL] Backend failed to start properly" -ForegroundColor Red
        exit 1
    }
}

# Step 3: Start Frontend (Vite)
Write-Host "`n[STEP 3/3] Starting Frontend (Port 5173)..." -ForegroundColor Yellow
$FRONTEND_PID = Start-ServiceWindow -Title "QuMail Frontend (Port 5173)" -Command "npm run dev" -WorkDir $FRONTEND_DIR -Color "Cyan"

if ($FRONTEND_PID) {
    $PIDS["Frontend"] = $FRONTEND_PID
    Write-Host "  Waiting for frontend to be ready..." -ForegroundColor Gray
    if (Test-ServiceHealth -Url "http://localhost:5173" -MaxRetries 20) {
        Write-Host "  [OK] Frontend Ready!" -ForegroundColor Green
    }
    else {
        Write-Host "  [WARN] Frontend may still be starting..." -ForegroundColor Yellow
    }
}

# Display summary
Write-Host "`n========================================================================================================" -ForegroundColor Green
Write-Host "SYSTEM READY - Cloud KM Mode" -ForegroundColor Green
Write-Host "========================================================================================================`n" -ForegroundColor Green

Write-Host "Services Running:" -ForegroundColor Cyan
Write-Host "  [1] Backend (FastAPI) : http://localhost:8000 (PID: $($PIDS['Backend']))" -ForegroundColor Blue
Write-Host "  [2] Frontend (Vite)   : http://localhost:5173 (PID: $($PIDS['Frontend']))" -ForegroundColor Cyan
Write-Host ""

Write-Host "Cloud KM Servers (Render):" -ForegroundColor Yellow
Write-Host "  - Sender KM   : https://qumail-km-sender.onrender.com" -ForegroundColor White
Write-Host "  - Receiver KM : https://qumail-km-receiver.onrender.com" -ForegroundColor White
Write-Host ""

Write-Host "Key Endpoints:" -ForegroundColor Yellow
Write-Host "  - Frontend App        : http://localhost:5173" -ForegroundColor White
Write-Host "  - Backend API Docs    : http://localhost:8000/docs" -ForegroundColor White
Write-Host "  - Backend Health      : http://localhost:8000/health" -ForegroundColor White
Write-Host ""

Write-Host "Quick Commands:" -ForegroundColor Yellow
Write-Host "  - Stop all services   : Get-Process python,node,uvicorn | Stop-Process -Force" -ForegroundColor White
Write-Host ""

Write-Host "========================================================================================================" -ForegroundColor Green
Write-Host ""

# Save PIDs to file for later cleanup
$PIDS | ConvertTo-Json | Out-File -FilePath (Join-Path $SCRIPT_DIR ".qumail_pids.json")

Write-Host "[SUCCESS] QuMail is ready! Open http://localhost:5173 in your browser" -ForegroundColor Green
Write-Host ""
