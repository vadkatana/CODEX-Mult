$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $url = 'http://127.0.0.1:7865'
    $health = $null
    try { $health = Invoke-RestMethod "$url/api/health" -TimeoutSec 2 } catch {}
    if ($health.app -eq 'toon-factory-studio') {
        Start-Process $url
        return
    }
    . ./scripts/activate.ps1
    $python = Join-Path $PSScriptRoot 'tools/studio/venv/Scripts/python.exe'
    $stamp = Get-Item 'tools/studio/built' -ErrorAction SilentlyContinue
    $inputs = @('studio/ui/src','studio/ui/public','studio/ui/index.html','studio/ui/package-lock.json',
                'studio/ui/package.json','studio/ui/tsconfig.json','studio/requirements.txt','setup-studio.ps1')
    if (!$stamp -or !(Test-Path $python) -or !(Test-Path studio/ui/dist/index.html) -or
        (Get-ChildItem -LiteralPath $inputs -File -Recurse | Where-Object { $_.LastWriteTimeUtc -gt $stamp.LastWriteTimeUtc })) {
        & ./setup-studio.ps1
    }
    & $python -B -m studio
    if ($LASTEXITCODE) { throw 'Studio stopped with an error.' }
} finally { Pop-Location }
