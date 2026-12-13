param([string]$Job)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Speech
$s=[System.Speech.Synthesis.SpeechSynthesizer]::new()
try{
 foreach($line in (Get-Content -Raw -Encoding utf8 -LiteralPath "$Job/tts.json"|ConvertFrom-Json)){
  $file=Join-Path $Job $line.wav
  if(Test-Path -LiteralPath $file){continue}
  $s.SelectVoice($line.name)
  $s.SetOutputToWaveFile("$file.part")
  try{$s.Speak([string]$line.text)}finally{$s.SetOutputToNull()}
  Move-Item -LiteralPath "$file.part" -Destination $file -Force
 }
}finally{$s.Dispose()}
