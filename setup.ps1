$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (!(Test-Path ".venv\Scripts\python.exe")) {
    py -3.12 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Install Python 3.12 or create the virtual environment manually." }
}
if (!(Test-Path ".env")) { Copy-Item ".env.example" ".env" }
& ".venv\Scripts\python.exe" -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
& ".venv\Scripts\python.exe" configure.py
Write-Host "Setup complete. Run: .\.venv\Scripts\python.exe run.py"
