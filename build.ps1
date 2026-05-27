# build.ps1 - run on Windows PowerShell to produce dist/screenshot-webpage.exe
$ErrorActionPreference = "Stop"

function Assert-LastExitCode {
    param([string]$Step)
    if ($LASTEXITCODE -ne 0) {
        throw "Step failed (exit $LASTEXITCODE): $Step"
    }
}

# Verify python is available and not the Microsoft Store shim.
$pythonVersion = & python --version 2>&1
if ($LASTEXITCODE -ne 0 -or $pythonVersion -match "Microsoft Store") {
    throw "python is not installed (or it's the Microsoft Store shim). Install Python 3.10+ from https://www.python.org/downloads/ and check 'Add python.exe to PATH'."
}
Write-Host "Using $pythonVersion"

if (-not (Test-Path .venv)) {
    python -m venv .venv
    Assert-LastExitCode "python -m venv .venv"
}
& .\.venv\Scripts\Activate.ps1

pip install --upgrade pip
Assert-LastExitCode "pip install --upgrade pip"

pip install -r requirements.txt
Assert-LastExitCode "pip install -r requirements.txt"

python -m playwright install chromium
Assert-LastExitCode "playwright install chromium"

# Discover Playwright's bundled Chromium path so we can bundle it.
$browsersPath = python -c "import os; from pathlib import Path; print(Path(os.environ.get('PLAYWRIGHT_BROWSERS_PATH') or (Path.home() / 'AppData' / 'Local' / 'ms-playwright')))"
Assert-LastExitCode "discover browsers path"
Write-Host "Bundling browsers from: $browsersPath"

if (-not (Test-Path $browsersPath)) {
    throw "Could not find Playwright browsers directory at $browsersPath"
}

# Clean previous build
if (Test-Path dist) { Remove-Item -Recurse -Force dist }
if (Test-Path build) { Remove-Item -Recurse -Force build }

pyinstaller `
    --noconfirm `
    --onefile `
    --name screenshot-webpage `
    --add-data "$browsersPath;ms-playwright" `
    --collect-all playwright `
    entry.py
Assert-LastExitCode "pyinstaller"

Write-Host "Build complete: dist\screenshot-webpage.exe"
