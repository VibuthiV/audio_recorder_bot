# setup.ps1 - One-time setup for the Google Meet Recorder Bot
Write-Host ""
Write-Host "=== Google Meet Recorder Bot - Setup ===" -ForegroundColor Cyan
Write-Host ""

# 1. Create virtual environment
if (-Not (Test-Path ".venv")) {
    Write-Host "[1/4] Creating virtual environment..." -ForegroundColor Yellow
    python -m venv .venv
} else {
    Write-Host "[1/4] Virtual environment already exists." -ForegroundColor Green
}

# 2. Activate venv
Write-Host "[2/4] Activating virtual environment..." -ForegroundColor Yellow
& ".venv\Scripts\Activate.ps1"

# 3. Install Python dependencies
Write-Host "[3/4] Installing Python packages..." -ForegroundColor Yellow
pip install -r requirements.txt

# 4. Install Playwright browser driver
Write-Host "[4/4] Installing Playwright Chromium driver..." -ForegroundColor Yellow
playwright install chromium

Write-Host ""
Write-Host "=== Setup complete! ===" -ForegroundColor Green
Write-Host ""
Write-Host "To run the bot:" -ForegroundColor Cyan
Write-Host "  .venv\Scripts\activate" -ForegroundColor White
Write-Host "  python bot.py" -ForegroundColor White
Write-Host ""
