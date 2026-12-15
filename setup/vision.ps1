# Optional CPU environment, isolated because MediaPipe 0.10 requires NumPy 1.x.
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    . ./scripts/activate.ps1
    $env:PIP_CACHE_DIR = Join-Path $env:TEMP 'vision-pip'
    $env:MPLCONFIGDIR = Join-Path $env:TEMP 'mpl'
    $dest = Join-Path $PWD.Path '.local/vision'
    $py = Join-Path $dest 'Scripts/python.exe'
    if (!(Test-Path -LiteralPath $py)) {
        & $env:TOON_PYTHON -m venv $dest
        if ($LASTEXITCODE) { throw 'Python 3.11 x64 required' }
    }
    & $py -m pip install --only-binary=:all: -r setup/vision.txt
    if ($LASTEXITCODE) { throw 'Cannot install optional pose detector' }
    & $py -I -c "import mediapipe as mp;print(mp.__version__)"
    if ($LASTEXITCODE) { throw 'MediaPipe import failed' }
} finally { Pop-Location }
