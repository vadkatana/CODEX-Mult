# Prepare exactly the reviewed Git object in a sibling worktree.
param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-f]{40}$')][string]$Commit,
    [string]$SourceRoot,
    [switch]$CheckoutOnly
)
$ErrorActionPreference = 'Stop'
if (!$SourceRoot) {
    Add-Type -AssemblyName System.Windows.Forms
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = 'Select your installed Toon Factory folder (with tools/runtime.json)'
    $dialog.ShowNewFolderButton = $false
    try {
        if ($dialog.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { return }
        $SourceRoot = $dialog.SelectedPath
    } finally { $dialog.Dispose() }
}
$source = (Get-Item -LiteralPath $SourceRoot).FullName
if (!(Test-Path -LiteralPath (Join-Path $source 'tools/runtime.json') -PathType Leaf)) {
    throw 'Select the original checkout after bootstrap.'
}
$prefix = & git -C $source rev-parse --show-prefix
if ($LASTEXITCODE -or $prefix) { throw 'Select the top level of the original Git checkout.' }
$common = & git -C $source rev-parse --path-format=absolute --git-common-dir
if ($LASTEXITCODE) { throw 'Git 2.31 or newer is required.' }
$folder = Join-Path (Split-Path -Parent $source) ('Toon-review-' + $Commit.Substring(0,10))
if (!(Test-Path -LiteralPath $folder)) {
    & git -C $source cat-file -e $Commit
    if ($LASTEXITCODE) {
        & git -C $source fetch --no-tags --no-recurse-submodules --no-write-fetch-head https://github.com/vadkatana/CODEX-Mult.git $Commit
        if ($LASTEXITCODE) { throw 'Download failed. No checkout created.' }
    }
    $resolved = & git -C $source rev-parse --verify "$Commit^{commit}"
    if ($LASTEXITCODE -or $resolved -ne $Commit) { throw 'Unexpected revision' }
    & git -C $source worktree add --detach $folder $Commit
    if ($LASTEXITCODE) { throw 'Cannot create an isolated worktree.' }
}
$target = Get-Item -Force -LiteralPath $folder
if ($target.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked review folder' }
$other = & git -C $folder rev-parse --path-format=absolute --git-common-dir
if ($LASTEXITCODE -or $other -ne $common) { throw 'An unrelated folder exists at the target path.' }
$head = & git -C $folder rev-parse --verify HEAD
if ($LASTEXITCODE -or $head -ne $Commit) { throw 'Existing review is at a different commit.' }
$branch = & git -C $folder branch --show-current
if ($LASTEXITCODE -or $branch) { throw 'The review must use a detached worktree.' }
$changes = & git -C $folder status --porcelain --untracked-files=normal
if ($LASTEXITCODE -or $changes) { throw 'Review worktree has local changes. Keep them and use a fresh folder.' }
Write-Output "Verified $Commit in $folder"
if (!$CheckoutOnly) {
    & (Join-Path $folder 'review-studio-v2.ps1') -SourceRoot $source
}
