param([string]$stage='proof',[int]$width=320,[int]$cols=3,[string]$numbers='')
Set-Location $PSScriptRoot\..
$names=if ($numbers){$numbers.Split(',')|ForEach-Object{'{0:d4}' -f [int]$_}}else{(Get-ChildItem "renders/night/$stage/*.png").BaseName}
$rows=[math]::Ceiling($names.Count/$cols)
$names|ForEach-Object{"file '../renders/night/$stage/$_.png'"}|Set-Content temp/night_list.txt -Encoding ascii
tools/bin/ffmpeg.exe -y -loglevel error -f concat -safe 0 -i temp/night_list.txt -vf "scale=$width`:-2,setsar=1,tile=${cols}x$rows" -frames:v 1 -q:v 2 "renders/night/$stage.jpg"
