Set-Location $PSScriptRoot\..
if ((Get-ChildItem renders/animation/????.png).Count -ne 120){throw 'Expected 120 frames'}
tools/bin/ffmpeg.exe -y -loglevel error -xerror -framerate 24 -start_number 1 -i renders/animation/%04d.png -c:v libx264 -preset fast -crf 16 -pix_fmt yuv420p -movflags +faststart exports/test.mp4
if ($LASTEXITCODE){throw 'Encode failed'}
tools/bin/ffprobe.exe -v error -count_frames -select_streams v:0 -show_entries stream=width,height,r_frame_rate,nb_read_frames,duration exports/test.mp4 | Tee-Object logs/export.txt
