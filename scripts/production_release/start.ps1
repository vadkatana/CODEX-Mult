param([string]$RootPath, [switch]$CheckFrames)
$ErrorActionPreference = 'Stop'
# Runs from the runtime subdirectory of a stand-alone release.
$release = Split-Path -Parent $PSScriptRoot
if (!$RootPath) {
    $candidate = $release
    for ($i=0; $i -lt 6 -and $candidate; $i++) {
        if (Test-Path -LiteralPath (Join-Path $candidate 'tools/runtime.json')) { $RootPath = $candidate; break }
        $candidate = Split-Path -Parent $candidate
    }
    if (!$RootPath) {
        $RootPath = Join-Path ([IO.Path]::GetPathRoot($release)) 'ToonFactory'
        if (!(Test-Path -LiteralPath (Join-Path $RootPath 'tools/runtime.json') -PathType Leaf)) {
            throw 'Drag the configured ToonFactory folder on the release drive onto the CMD file.'
        }
    }
}
$root = (Get-Item -LiteralPath $RootPath).FullName
$config = Get-Content -LiteralPath (Join-Path $root 'tools/runtime.json') -Raw -Encoding UTF8 | ConvertFrom-Json
function Resolve-ProductionBinary([string] $File) {
    if (![IO.Path]::IsPathRooted($File)) { $File = Join-Path $root $File }
    if (!(Test-Path -LiteralPath $File -PathType Leaf)) { throw "Missing $File" }
    return $File
}
$pythonExe = Resolve-ProductionBinary $config.python
$blender = Resolve-ProductionBinary $config.blender
$ffmpeg = Resolve-ProductionBinary 'tools/bin/ffmpeg.exe'
$ffprobe = Resolve-ProductionBinary 'tools/bin/ffprobe.exe'
if (!$CheckFrames -and (Get-Process blender -ErrorAction SilentlyContinue)) { throw 'Close other Blender sessions before rendering.' }
$env:TEMP = $env:TMP = Join-Path $root 'temp'
$env:BLENDER_USER_RESOURCES = Join-Path $root 'temp/blender'
New-Item -ItemType Directory -Force -Path $env:TEMP,$env:BLENDER_USER_RESOURCES | Out-Null
if ([IO.Path]::GetPathRoot($release) -ne [IO.Path]::GetPathRoot($root)) {
    throw 'Extract the release on the project drive first.'
}
$arguments = @('-I','-B','-X','utf8',(Join-Path $PSScriptRoot 'deliver.py'),$release,
    '--project',$root,'--blender',$blender,'--ffmpeg',$ffmpeg,'--ffprobe',$ffprobe)
if ($CheckFrames) { $arguments += '--check-frames' }
elseif (Test-Path -LiteralPath (Join-Path $release 'verify.only')) { $arguments += '--verify' }
else {
    $budget = (Get-Content -LiteralPath (Join-Path $release 'release.json') -Raw -Encoding UTF8 | ConvertFrom-Json).vram_mib
    if ($budget) { $arguments += @('--vram', [string]$budget) }
}
& $pythonExe @arguments
exit $LASTEXITCODE
