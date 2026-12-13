Set-Location -LiteralPath (Split-Path $PSScriptRoot)
. "$PSScriptRoot/activate.ps1"
$env:TEMP=$env:TMP="$PWD\temp"
$env:BLENDER_USER_RESOURCES="$PWD\temp\blender"
& $env:TOON_BLENDER -b --factory-startup --python-exit-code 1 -P tests/check.py *> logs/check.txt
Get-Content logs/check.txt
