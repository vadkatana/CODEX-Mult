Set-Location -LiteralPath (Split-Path $PSScriptRoot)
. "$PSScriptRoot/activate.ps1"
$env:TEMP=$env:TMP="$PWD\temp"
$env:PYTHONDONTWRITEBYTECODE='1'
if((Get-ChildItem renders/night/frames/????.png).Count -ne 240){throw "Missing frames"}
& (Join-Path (Split-Path $env:TOON_BLENDER) '5.2/python/bin/python.exe') -B engine/night/sound.py
if($LASTEXITCODE){throw 'Mix failed'}
tools/bin/ffmpeg.exe -y -v error -xerror -framerate 24 -start_number 1 -i renders/night/frames/%04d.png -c:v libx264 -crf 15 -preset fast -pix_fmt yuv420p -movflags +faststart exports/night_silent.mp4
if($LASTEXITCODE){throw 'Encoding failed'}
tools/bin/ffmpeg.exe -y -v error -xerror -i exports/night_silent.mp4 -i exports/night.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -movflags +faststart exports/night.mp4
if($LASTEXITCODE){throw 'Mux failed'}
tools/bin/ffprobe.exe -v error -count_frames -show_entries stream=codec_name,width,height,r_frame_rate,nb_read_frames,duration,sample_rate,channels exports/night.mp4|Tee-Object logs/night_export.txt
foreach($n in '0005','0066','0092','0118','0145','0180','0206','0237'){Copy-Item "renders/night/frames/$n.png" renders/night/stills}
./scripts/night_sheet.ps1 stills 480 2
tools/bin/ffmpeg.exe -y -v error -i exports/night.mp4 -vf "fps=3,scale=256:144,tile=5x6" -frames:v 1 -q:v 2 renders/night/film.jpg
