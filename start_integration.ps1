# Start Backend and Frontend Servers for Integration Testing

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Water Boundary Detector - Integration" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Kill any existing processes
Write-Host "Cleaning up existing processes..." -ForegroundColor Yellow
Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*uvicorn*" } | Stop-Process -Force -ErrorAction SilentlyContinue
Get-Process node -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*vite*" } | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

# Start Backend
Write-Host "Starting Backend Server (port 8000)..." -ForegroundColor Green
$backend = Start-Process python -ArgumentList "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000" -PassThru -WindowStyle Hidden
Write-Host "Backend PID: $($backend.Id)" -ForegroundColor Gray
Start-Sleep -Seconds 5

# Check if backend started
try {
    $response = Invoke-WebRequest -Uri "http://localhost:8000/" -UseBasicParsing -TimeoutSec 5
    $data = $response.Content | ConvertFrom-Json
    if ($data.status -eq "ready") {
        Write-Host "[OK] Backend is ready!" -ForegroundColor Green
    } else {
        Write-Host "[WARN] Backend started but model not loaded" -ForegroundColor Yellow
    }
} catch {
    Write-Host "[ERROR] Backend failed to start: $_" -ForegroundColor Red
    exit 1
}

# Start Frontend
Write-Host ""
Write-Host "Starting Frontend Server (port 8080)..." -ForegroundColor Green
Set-Location ui
$frontend = Start-Process npm -ArgumentList "run", "dev" -PassThru -WindowStyle Normal
Write-Host "Frontend PID: $($frontend.Id)" -ForegroundColor Gray
Set-Location ..

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Servers Started Successfully!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Backend:  http://localhost:8000" -ForegroundColor Cyan
Write-Host "Frontend: http://localhost:8080" -ForegroundColor Cyan
Write-Host ""
Write-Host "Press Ctrl+C to stop both servers" -ForegroundColor Yellow
Write-Host ""

# Wait for user interrupt
try {
    while ($true) {
        Start-Sleep -Seconds 1
    }
} finally {
    Write-Host ""
    Write-Host "Stopping servers..." -ForegroundColor Yellow
    Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $frontend.Id -Force -ErrorAction SilentlyContinue
    Write-Host "Servers stopped." -ForegroundColor Green
}

