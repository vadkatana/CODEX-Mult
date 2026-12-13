param([string]$mode='front')
Set-Location -LiteralPath (Split-Path $PSScriptRoot)
. "$PSScriptRoot/activate.ps1"
$env:TEMP=$env:TMP="$PWD\temp"
$env:BLENDER_USER_RESOURCES="$PWD\temp\blender"
$env:PYTHONDONTWRITEBYTECODE='1'
& $env:TOON_BLENDER -b --factory-startup --python-exit-code 1 -P scripts/build.py -- $mode *> "logs/$mode.txt"
Get-Content "logs/$mode.txt" -Tail 14
exit $LASTEXITCODE
