$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Repository = Split-Path -Parent $ScriptDir

$Python = Get-Command "py" -ErrorAction SilentlyContinue
if ($Python) {
    & py -3 -m pip install --upgrade pip
    & py -3 -m pip install --upgrade $Repository
}
else {
    $Python = Get-Command "python" -ErrorAction SilentlyContinue
    if (-not $Python) {
        throw "Python 3 was not found. Install Python 3 and rerun this script."
    }
    & python -m pip install --upgrade pip
    & python -m pip install --upgrade $Repository
}
