param([string]$Job,[string]$Folder='previews',[int]$Columns=2,[int]$Width=432,[string]$Frames='')
Set-Location $PSScriptRoot\..
$names=if ($Frames){$Frames.Split(',')|ForEach-Object{'{0:d6}' -f [int]$_}}else{(Get-ChildItem "$Job/$Folder/??????.png").BaseName}
$rows=[math]::Ceiling($names.Count/$Columns)
$names|ForEach-Object{"file '$Folder/$_.png'"} |Set-Content "$Job/$Folder.txt" -Encoding ascii
tools/bin/ffmpeg.exe -y -v error -f concat -safe 0 -i "$Job/$Folder.txt" -vf "scale=$Width`:-2,setsar=1,tile=${Columns}x$rows" -frames:v 1 -q:v 2 "$Job/$Folder.jpg"
