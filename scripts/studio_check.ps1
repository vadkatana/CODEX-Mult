param([Parameter(Mandatory=$true)][string]$Job)
Set-Location $PSScriptRoot\..
$ErrorActionPreference='Stop'
$jobPath=Resolve-Path $Job
tools/bin/ffmpeg.exe -y -hide_banner -xerror -i "$jobPath/film.mp4" -af ebur128=peak=true -f null - 2>"$jobPath/logs/decode.txt"
if($LASTEXITCODE){throw 'Decode failed'}
$grid=if((Get-Content "$jobPath/story.json" -Raw |ConvertFrom-Json).duration -eq 9){"3x6"}else{"4x5"}
tools/bin/ffmpeg.exe -y -v error -i "$jobPath/film.mp4" -vf "fps=2,scale=320:180,tile=$grid" -q:v 2 -frames:v 1 "$jobPath/film.jpg"
if($LASTEXITCODE){throw 'Sheet failed'}
Get-Content "$jobPath/logs/decode.txt" -Tail 14
python -B tests/studio/inspect_frames.py $jobPath
if($LASTEXITCODE){throw 'QA failed'}

