#requires -Version 7.0
# No checkout, fetch, installation, render or modification of an existing scene.
param(
    [Parameter(Mandatory)][string]$LocalRoot,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{40}$')][string]$CloudSha,
    [string]$Branch='codex/local-phase4-combat',
    [string]$OutputRoot,
    [string]$PythonExe,
    [string]$BlenderExe,
    [ValidateRange(1,9999)][int]$Frames=180,
    [switch]$ProbeGpu
)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$false
$root=(Get-Item -LiteralPath $LocalRoot).FullName
if (!$OutputRoot) { $OutputRoot=$root }
$out=Get-Item -LiteralPath $OutputRoot
if (!$out.PSIsContainer) { throw 'OutputRoot must be an existing directory' }
$runtime=Join-Path $root 'tools/runtime.json'
$config=if(Test-Path -LiteralPath $runtime){Get-Content -Raw -LiteralPath $runtime | ConvertFrom-Json}
function Find-ToonBinary([string[]]$Candidates) {
    foreach ($item in $Candidates) {
        if (!$item) { continue }
        $file=if([IO.Path]::IsPathRooted($item)){$item}else{Join-Path $root $item}
        if (Test-Path -LiteralPath $file -PathType Leaf) { return (Get-Item -LiteralPath $file).FullName }
        $app=Get-Command -Name $item -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($app) { return $app.Source }
    }
}
function Get-ToonVersion([string]$File,[string]$Flag='--version') {
    if (!$File) {return}
    try {
        $version=& $File $Flag 2>&1
        if ($LASTEXITCODE -eq 0) { return [string]($version | Select-Object -First 1) }
    } catch {return}
}
$python=Find-ToonBinary @($PythonExe,'tools/studio/venv/Scripts/python.exe',$config.python,'python')
$blender=Find-ToonBinary @($BlenderExe,$config.blender,$env:TOON_BLENDER,'blender')
$gitVersion=Get-ToonVersion (Find-ToonBinary @('git'))
$blenderVersion=Get-ToonVersion $blender
$ffmpeg=Get-ToonVersion (Find-ToonBinary @('tools/bin/ffmpeg.exe','ffmpeg')) '-version'
$ffprobe=Get-ToonVersion (Find-ToonBinary @('tools/bin/ffprobe.exe','ffprobe')) '-version'
$problems=[Collections.Generic.List[string]]::new()
$revision=$null
$modules=$null
if (!$gitVersion) { $problems.Add('Missing Git') }
if (!$python) { $problems.Add('Missing Python') } else {
    $moduleInfo=& $python -B -c "import json,sys,importlib.util as u;print(json.dumps(dict(version=sys.version.split()[0],missing=[x for x in ('numpy','fastapi','pydantic','uvicorn') if not u.find_spec(x)])));sys.exit(sys.version_info<(3,11))"
    if ($LASTEXITCODE) { $problems.Add('Python 3.11 or newer required') }
    if ($moduleInfo) {
        $modules=$moduleInfo | ConvertFrom-Json
        if ($modules.missing.Count) { $problems.Add('Studio dependencies missing') }
    }
    if ($gitVersion) {
        $raw=& $python -B (Join-Path $PSScriptRoot 'integration.py') check $root --branch $Branch --cloud $CloudSha
        if ($LASTEXITCODE) { $problems.Add('Git preflight blocked') }
        if ($raw) { $revision=($raw -join [Environment]::NewLine) | ConvertFrom-Json }
    }
}
if ($blenderVersion -notmatch '^Blender 5\.2\.1(\s|$)') { $problems.Add('Expected Blender 5.2.1') }
if (!$ffmpeg -or !$ffprobe) { $problems.Add('Missing FFmpeg or FFprobe') }
$cards=@()
$ram=$null
if ($IsWindows) {
    try {
        $cards=@(Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,Status,VideoProcessor)
        $ram=(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory * 1KB
        if (!($cards | Where-Object Status -eq 'OK')) { $problems.Add('No healthy video adapter reported') }
        if ($ram -lt 1536MB) { $problems.Add('Memory pressure') }
    } catch { $problems.Add('Could not query Windows GPU or RAM') }
} else { $problems.Add('Windows checks unavailable on this host') }
$drive=[IO.DriveInfo]::new($out.PSDrive.Root)
$reserve=3GB + $Frames * 16MB
if ($drive.AvailableFreeSpace -lt $reserve) { $problems.Add('Insufficient render reserve') }
$busy=@(Get-Process -Name blender -ErrorAction SilentlyContinue).Count
if ($busy) { $problems.Add('Blender already running') }
$graphics=$null
if ($ProbeGpu -and !$busy -and $drive.AvailableFreeSpace -ge $reserve -and (!$IsWindows -or $ram -ge 1536MB) -and $blenderVersion -match '^Blender 5\.2\.1(\s|$)') {
    $response=& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P (Join-Path $PSScriptRoot 'gpu_probe.py') 2>&1
    $line=$response | Where-Object { "$_" -like 'TOON_GPU *' } | Select-Object -First 1
    if ($LASTEXITCODE -or !$line) { $problems.Add('Blender GPU probe failed') }
    else { $graphics=$line.Substring(9) | ConvertFrom-Json }
}
[ordered]@{
    ok=($problems.Count -eq 0); blockers=$problems; git=$gitVersion; revision=$revision
    python=$python; modules=$modules; blender=$blenderVersion; blenderPath=$blender
    ffmpeg=$ffmpeg; ffprobe=$ffprobe; powershell=$PSVersionTable.PSVersion.ToString()
    windows=$IsWindows; adapters=$cards; blenderGpu=$graphics; freeRamBytes=$ram
    drive=$drive.Name; freeBytes=$drive.AvailableFreeSpace; reserveBytes=$reserve; frames=$Frames
} | ConvertTo-Json -Depth 8
if ($problems.Count) {exit 2}
