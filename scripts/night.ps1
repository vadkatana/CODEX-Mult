param([string]$mode='block',[string]$frames='')
Set-Location -LiteralPath (Split-Path $PSScriptRoot)
. "$PSScriptRoot/activate.ps1"
$env:TEMP=$env:TMP="$PWD\temp"
$env:BLENDER_USER_RESOURCES="$PWD\temp\blender"
$env:PYTHONDONTWRITEBYTECODE='1'
& $env:TOON_BLENDER -b --factory-startup --python-exit-code 1 -P engine/night/main.py -- $mode $frames *> "logs/night_$mode.txt"
Get-Content "logs/night_$mode.txt" -Tail 10
exit $LASTEXITCODE
