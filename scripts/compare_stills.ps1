param([Parameter(Mandatory=$true)][string]$Before,[Parameter(Mandatory=$true)][string]$After,[string]$Seconds='0.5,2.4,5.9,7.3,9.7')
Set-Location $PSScriptRoot\..
$ErrorActionPreference='Stop'
$font=((Join-Path $env:WINDIR 'Fonts/arialbd.ttf').Replace('\','/').Replace(':','\:'))
$times=$Seconds.Split(',');$sources=@();$filters=@();$stack='';$index=0
foreach ($folder in @($Before,$After)) {
 $d=Get-Content -Raw "$folder/story.json"|ConvertFrom-Json
 $list=''
 foreach ($second in $times){
  $num=1+[math]::Floor([double]$second*$d.fps)
  $frame='{0:d6}.png' -f [int]$num
  $sources+=@('-i',"$folder/frames/$frame")
  $filters+="[$index]scale=512:288:flags=lanczos,setsar=1,pad=512:292:0:0:0x101924[fr$index]"
  $list+="[fr$index]"
  $index++
 }
 $label=if($folder -eq $Before){'BEFORE'}else{'AFTER'}
 $filters+="$($list)vstack=inputs=$($times.Count),pad=528:ih+62:8:56:0x101924,drawtext=fontfile='$font':text='$label    /    $($d.fps) FPS':fontsize=22:fontcolor=0xffdeb1:x=18:y=16[$label]"
 $stack+="[$label]"
}
$filters+="$($stack)hstack=inputs=2[out]"
& tools/bin/ffmpeg.exe -y -v error @sources -filter_complex ($filters -join ';') -map '[out]' -frames:v 1 -q:v 2 "$After/before_after.jpg"
if($LASTEXITCODE){throw 'Comparison failed'}

