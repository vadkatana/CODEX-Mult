param([string]$version='proof')
Set-Location -LiteralPath (Split-Path $PSScriptRoot)
. "$PSScriptRoot/activate.ps1"
$env:TEMP=$env:TMP="$PWD\temp"
$env:BLENDER_USER_RESOURCES="$PWD\temp\blender"
& $env:TOON_BLENDER -b "scenes/night_$version.blend" --python-exit-code 1 -P tests/night.py *> "logs/night_check_$version.txt"
Get-Content "logs/night_check_$version.txt"
