# Run inside the review worktree after review-studio-v2.ps1 has prepared the tools.
param([switch]$Offline, [string[]]$Take)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    . ./scripts/activate.ps1
    if (Get-Process blender -ErrorAction SilentlyContinue) { throw 'Close Blender before importing clips' }
    $options = @('--fetch-cmu')
    if ($Offline) { $options = @('--cmu','temp/cmu') }
    if ($Take) {
        foreach ($id in $Take) { $options += @('--take',$id) }
    } else { $options += @('--library','--extended') }
    & $env:TOON_BLENDER -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/motion_bank.py -- @options
    if ($LASTEXITCODE) { throw 'Bank import stopped. Rerun to resume.' }
    if (!$Take) {
        & ./tools/studio/venv/Scripts/python.exe -B tests/cinema/library2.py
        if ($LASTEXITCODE) { throw 'Bank validation failed' }
    }
} finally { Pop-Location }
