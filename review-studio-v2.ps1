# Run inside an isolated review worktree. Only the tool paths and two codecs are reused.
param([string]$SourceRoot, [switch]$PrepareOnly, [switch]$CheckOnly, [switch]$Phase2, [switch]$Vision)
$ErrorActionPreference = 'Stop'
function Get-ReviewDigest([string]$Path) {
    $stream = [IO.File]::OpenRead((Get-Item -LiteralPath $Path).FullName)
    $hash = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($hash.ComputeHash($stream)) }
    finally { $stream.Dispose(); $hash.Dispose() }
}
Push-Location -LiteralPath $PSScriptRoot
try {
    if (!$SourceRoot) {
        $common = & git rev-parse --path-format=absolute --git-common-dir
        if ($LASTEXITCODE) { throw 'Drag the configured original checkout onto REVIEW_STUDIO_V2.cmd' }
        $SourceRoot = Split-Path -Parent $common
    }
    $source = (Get-Item -LiteralPath $SourceRoot).FullName
    if ($source -eq (Get-Item -LiteralPath $PSScriptRoot).FullName) {
        throw 'Use an isolated Git worktree. See docs/coordination/HANDOFF.md'
    }
    $config = Get-Content -LiteralPath (Join-Path $source 'tools/runtime.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $runtime = @{}
    foreach ($name in @('python','blender','pwsh')) {
        $file = $config.$name
        if (![IO.Path]::IsPathRooted($file)) { $file = Join-Path $source $file }
        if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing $name in existing installation" }
        $runtime[$name] = (Get-Item -LiteralPath $file).FullName
    }
    foreach ($folder in @('tools','tools/bin','temp','projects','.local')) {
        if ((Test-Path -LiteralPath $folder) -and ((Get-Item -Force -LiteralPath $folder).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Use a clean review worktree without linked folders: $folder"
        }
    }
    New-Item -ItemType Directory -Force -Path 'tools/bin','temp' | Out-Null
    if (Test-Path -LiteralPath 'tools/runtime.json') {
        $prior = Get-Content -LiteralPath 'tools/runtime.json' -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($name in $runtime.Keys) {
            if ($prior.$name -ne $runtime[$name]) { throw "Existing configuration differs for $name. Use a fresh worktree." }
        }
    }
    foreach ($name in @('ffmpeg.exe','ffprobe.exe')) {
        $rel = "tools/bin/$name"
        $from = Join-Path $source $rel
        if (!(Test-Path -LiteralPath $rel)) { Copy-Item -LiteralPath $from -Destination $rel }
        if ((Get-ReviewDigest $from) -ne (Get-ReviewDigest $rel)) {
            throw "Existing $name differs. Use a fresh worktree."
        }
    }
    if (!(Test-Path -LiteralPath 'tools/runtime.json')) {
        $runtime | ConvertTo-Json | Set-Content -LiteralPath 'tools/runtime.json' -Encoding UTF8
    }
    if ($PrepareOnly) { return }
    if (Get-Process blender -ErrorAction SilentlyContinue) { throw 'Run this review after the current Blender session.' }
    . ./scripts/activate.ps1
    $env:TOON_STUDIO_LIBRARY = 'review_v2'
    $env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
    $env:PIP_CACHE_DIR = Join-Path $env:TEMP 'studio-pip'
    $env:OPENBLAS_NUM_THREADS = '1'
    $pyReview = Join-Path $PSScriptRoot 'tools/studio/venv/Scripts/python.exe'
    if (!$CheckOnly) {
        $nodeDir = Join-Path $source 'tools/studio/node-v22.22.0-win-x64'
        if (Test-Path -LiteralPath (Join-Path $nodeDir 'npm.cmd') -PathType Leaf) {
            $env:PATH = "$nodeDir;$env:PATH"
        }
        & ./setup-studio.ps1
        & $pyReview -m pip install --only-binary=:all: numpy==2.3.5 httpx==0.28.1
        if ($LASTEXITCODE) { throw 'Studio test dependencies failed' }
        & ./setup-studio-v2.ps1 -PythonExe $pyReview
        $models = @('Lantern','WaterBottle','BoomBox')
        if ($Phase2) { $models += @('SheenChair','GlassVaseFlowers','ToyCar') + @((Get-Content -Raw -Encoding UTF8 catalog/city.json | ConvertFrom-Json).PSObject.Properties.Name) }
        & $pyReview -B -m engine.production.set_assets --fetch @models
        if ($LASTEXITCODE) { throw 'Asset download failed' }
        if ($Vision) { & ./setup/vision.ps1 }
        $options = @('--fetch-cmu','--extended')
        if ($Phase2) { $options += '--library' }
        & $env:TOON_BLENDER -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/motion_bank.py -- @options
        if ($LASTEXITCODE) { throw 'CMU import failed' }
    }
    $reviewOptions = @('--blender',$env:TOON_BLENDER)
    if ($Phase2) { $reviewOptions += '--phase2' }
    & $pyReview -B setup/review_v2.py @reviewOptions
    if ($LASTEXITCODE) { throw 'Review failed. See temp/review-v2.json' }
    if (!$CheckOnly) {
        & $pyReview -B -m studio --port 7867
        if ($LASTEXITCODE) { throw 'Could not start Studio review on port 7867' }
    }
} finally { Pop-Location }
