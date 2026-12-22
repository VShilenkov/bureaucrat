$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Repository = Split-Path -Parent $ScriptDir
$VenvDir = Join-Path $Repository ".venv"

$Python = Get-Command "py" -ErrorAction SilentlyContinue
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    if ($Python) {
        & py -3 -m venv $VenvDir
    }
    else {
        $Python = Get-Command "python" -ErrorAction SilentlyContinue
        if (-not $Python) {
            throw "Python 3 was not found. Install Python 3 and rerun this script."
        }
        & python -m venv $VenvDir
    }
}

& $VenvPython -m pip install --upgrade pip setuptools wheel
& $VenvPython -m pip install --editable "$Repository[dev]"

Write-Host ""
Write-Host "Development environment is ready: $VenvDir"
Write-Host "Activate it with:"
Write-Host "  .\.venv\Scripts\Activate.ps1"
