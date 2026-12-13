Set-Location $PSScriptRoot\..
function Build-Sheet($names,$scale,$tile,$out){
 $names|ForEach-Object{"file '../renders/character/$_.png'"} | Set-Content temp/list.txt -Encoding ascii
 tools/bin/ffmpeg.exe -y -loglevel error -f concat -safe 0 -i temp/list.txt -vf "scale=$scale,setsar=1,tile=$tile" -frames:v 1 "renders/$out.png"
}
Build-Sheet @('neutral','smile','anger','surprise','fear','sad','confident','doubt','squint','blink').ForEach({'emo_'+$_}) '360:-1' '5x2' emotions
Build-Sheet @('front','threequarter','side','back','cross','action') '270:480' '6x1' lineup
Build-Sheet (Get-ChildItem renders/character/sample*.png).BaseName '320:180' '3x3' samples
