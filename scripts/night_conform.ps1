# Promote only the reviewed retake ranges and keep the original pass.
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot\..
$range=@(20..77)+@(93..114)
if((Get-ChildItem renders/night/patch/*.png).Count -ne $range.Count){throw 'Retake incomplete'}
if((Get-ChildItem renders/night/frames/*.png).Count -ne 240){throw 'Original pass incomplete'}
if(Test-Path scenes/night_v1.blend){throw 'Version already archived'}
New-Item -ItemType Directory -Force renders/night/v1 | Out-Null
foreach($f in $range){
 $name='{0:d4}.png' -f $f
 if(!(Test-Path "renders/night/patch/$name")){throw "Missing $name"}
 Copy-Item "renders/night/frames/$name" renders/night/v1
}
Copy-Item scenes/night_final.blend scenes/night_v1.blend
Copy-Item scenes/night_patch.blend scenes/night_final.blend
Copy-Item renders/night/patch/*.png renders/night/frames
$times=@{}
foreach($file in 'logs/night_final.txt','logs/night_patch.txt'){
 foreach($line in Get-Content $file){
  if($line -match '^FRAME (\d+) ([0-9.]+)'){
   $times[[int]$Matches[1]]=[double]::Parse($Matches[2],[cultureinfo]::InvariantCulture)
  }
 }
}
if($times.Count -ne 240){throw 'Check per-frame render logs'}
1..240|ForEach-Object{
 [PSCustomObject]@{Frame=$_;Seconds=$times[$_];Pass=if($_ -in $range){'patch'}else{'base'}}
} | Export-Csv logs/night_timing.csv -NoTypeInformation
$times.Values|Measure-Object -Average -Sum -Minimum -Maximum
