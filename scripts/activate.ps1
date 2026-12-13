# Dot-source after bootstrap. All settings are scoped to this process.
$tfRoot = Split-Path -Parent $PSScriptRoot
$tfConfig = Join-Path $tfRoot 'tools/runtime.json'
if (-not (Test-Path -LiteralPath $tfConfig)) { throw 'Run bootstrap.ps1 in the checkout first.' }
$tfSettings = Get-Content -LiteralPath $tfConfig -Raw -Encoding UTF8 | ConvertFrom-Json
function Get-ToonToolPath([string]$Path) {
 if ([IO.Path]::IsPathRooted($Path)) { return $Path }
 return Join-Path $tfRoot $Path
}
$env:TOON_BLENDER = Get-ToonToolPath $tfSettings.blender
$env:TOON_PYTHON = Get-ToonToolPath $tfSettings.python
$env:TEMP = $env:TMP = Join-Path $tfRoot 'temp'
$env:BLENDER_USER_RESOURCES = Join-Path $tfRoot 'temp/blender'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '1'
$env:PATH = (@((Split-Path $env:TOON_PYTHON),(Split-Path (Get-ToonToolPath $tfSettings.pwsh)),(Join-Path $tfRoot 'tools/bin'),$env:PATH) -join ';')

