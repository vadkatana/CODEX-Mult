# The launcher makes no persistent environment or policy changes.
$ErrorActionPreference = 'Stop'
$root = $env:TF_TRANSFER_ROOT
if (!$root) {
    $candidate = $PSScriptRoot
    for ($i=0; $i -lt 3 -and $candidate; $i++) {
        if (Test-Path -LiteralPath (Join-Path $candidate 'production') -PathType Container) {
            $root = $candidate
            break
        }
        $candidate = Split-Path -Parent $candidate
    }
}
if (!$root) {
    $candidate = Join-Path ([IO.Path]::GetPathRoot($PSScriptRoot)) 'ToonFactory'
    if (Test-Path -LiteralPath (Join-Path $candidate 'production') -PathType Container) {
        $root = $candidate
    }
}
if (!$root) { throw 'Drag the ToonFactory folder onto Package.cmd.' }
$root = (Get-Item -LiteralPath $root).FullName
$config = Join-Path $root 'tools/runtime.json'
$candidates = @()
if (Test-Path -LiteralPath $config -PathType Leaf) {
    $exe = (Get-Content -Raw -Encoding UTF8 -LiteralPath $config | ConvertFrom-Json).python
    if ($exe) {
        if (![IO.Path]::IsPathRooted($exe)) { $exe = Join-Path $root $exe }
        $candidates += $exe
    }
}
$candidates += (Join-Path $root 'tools/python311/python.exe')
$pythonPath = 'python'
foreach ($exe in $candidates) {
    if (Test-Path -LiteralPath $exe -PathType Leaf) { $pythonPath = $exe; break }
}
& $pythonPath -I -B -X utf8 (Join-Path $PSScriptRoot 'handoff.py') collect $root
exit $LASTEXITCODE
