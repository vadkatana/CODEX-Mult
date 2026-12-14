param([string]$PythonExe = 'python', [string]$Wheelhouse)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
$prior = @($env:TEMP, $env:TMP, $env:TMPDIR, $env:PIP_CACHE_DIR)
try {
    $tmp = (New-Item -ItemType Directory -Force -Path 'temp/editorial').FullName
    $env:TEMP = $env:TMP = $env:TMPDIR = $tmp
    $env:PIP_CACHE_DIR = Join-Path $tmp 'wheels'
    $tag = & $PythonExe -I -c "import sys,struct; assert sys.version_info[:2] in [(3,11),(3,12)] and struct.calcsize('P')==8; print(sys.implementation.cache_tag)"
    if ($LASTEXITCODE) { throw 'Use CPython 3.11 or 3.12 x64' }
    $target = Join-Path $PSScriptRoot ".local/otio-0.18.1/$tag"
    if (!(Test-Path -LiteralPath $target)) {
        $stage = Join-Path $tmp ([guid]::NewGuid().ToString())
        $options = @()
        if ($Wheelhouse) { $options = @('--no-index', '--find-links', $Wheelhouse) }
        & $PythonExe -m pip install --disable-pip-version-check --target $stage --only-binary=:all: --no-deps --require-hashes -r setup/editorial.lock @options
        if ($LASTEXITCODE) { throw 'Wheel installation failed' }
        & $PythonExe -I -c "import sys; sys.path.insert(0,sys.argv[1]); import opentimelineio as otio; assert otio.__version__=='0.18.1'" $stage
        if ($LASTEXITCODE) { throw 'OTIO load failed' }
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
        [IO.Directory]::Move($stage, $target)
    }
    & $PythonExe -B tests/production/editorial_runtime.py
    if ($LASTEXITCODE) { throw 'OTIO self-test failed' }
} finally {
    $env:TEMP, $env:TMP, $env:TMPDIR, $env:PIP_CACHE_DIR = $prior
    Pop-Location
}
