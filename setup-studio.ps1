# PowerShell 5.1 or 7. Uses the machine configuration written by bootstrap.ps1.
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    . ./scripts/activate.ps1
    $tools = Join-Path $PSScriptRoot 'tools/studio'
    New-Item -ItemType Directory -Force -Path $tools, $env:TEMP | Out-Null
    $env:PIP_CACHE_DIR = Join-Path $env:TEMP 'studio-pip'
    $env:npm_config_cache = Join-Path $env:TEMP 'studio-npm'
    $py = Join-Path $tools 'venv/Scripts/python.exe'
    if (!(Test-Path -LiteralPath $py)) {
        & $env:TOON_PYTHON -m venv (Join-Path $tools 'venv')
        if ($LASTEXITCODE) { throw 'Cannot create the Studio venv.' }
    }
    & $py -m pip install --disable-pip-version-check --only-binary=:all: -r studio/requirements.txt
    if ($LASTEXITCODE) { throw 'Cannot install Studio requirements.' }

    $node = Get-Command node.exe -ErrorAction SilentlyContinue
    $available = $false
    if ($node -and (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
        $current = [version](& $node.Source -p 'process.versions.node')
        $available = ($current.Major -eq 20 -and $current.Minor -ge 19) -or $current -ge [version]'22.12.0'
    }
    if (!$available) {
        $package = 'node-v22.22.0-win-x64'
        $portable = Join-Path $tools $package
        if (!(Test-Path -LiteralPath (Join-Path $portable 'npm.cmd'))) {
            $archive = Join-Path $env:TEMP "$package.zip"
            $hash = 'c97fa376d2becdc8863fcd3ca2dd9a83a9f3468ee7ccf7a6d076ec66a645c77a'
            Invoke-WebRequest "https://nodejs.org/dist/v22.22.0/$package.zip" -UseBasicParsing -OutFile $archive
            if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $hash) { throw 'Node archive checksum failed.' }
            Expand-Archive -LiteralPath $archive -DestinationPath $tools -Force
        }
        $env:PATH = "$portable;$env:PATH"
    }
    Push-Location studio/ui
    try {
        & npm.cmd ci --include=dev --no-audit --no-fund
        if ($LASTEXITCODE) { throw 'npm ci failed.' }
        & npm.cmd run build
        if ($LASTEXITCODE) { throw 'UI build failed.' }
    } finally { Pop-Location }
    Set-Content -LiteralPath (Join-Path $tools 'built') -Value '5' -Encoding ASCII
} finally { Pop-Location }
