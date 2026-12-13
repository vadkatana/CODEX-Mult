param([Parameter(Mandatory=$true)][string]$Job)
Set-Location -LiteralPath (Split-Path $PSScriptRoot)
. "$PSScriptRoot/activate.ps1"
$env:TEMP=$env:TMP="$PWD\temp"
$env:BLENDER_USER_RESOURCES="$PWD\temp\blender"
& $env:TOON_BLENDER -b "$Job/scene.blend" -t 2 --python-exit-code 1 -P tests/studio/scene.py *> "$Job/logs/rig_check.log"
Get-Content "$Job/logs/rig_check.log" -Tail 9
exit $LASTEXITCODE
