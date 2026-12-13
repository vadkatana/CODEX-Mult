# Windows x64, Windows PowerShell 5.1 or PowerShell 7
[CmdletBinding()]
param([string]$DownloadCache, [string]$BlenderPath=$env:TOON_BLENDER, [string]$PythonPath, [switch]$VerifyOnly)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
if (-not [Environment]::Is64BitProcess -or $env:OS -ne 'Windows_NT' -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {throw 'Use Windows x64 PowerShell.'}
$root=$PSScriptRoot
if (!$DownloadCache) {$DownloadCache=Join-Path $root 'temp/downloads'}
$DownloadCache=[IO.Path]::GetFullPath($DownloadCache)
Push-Location -LiteralPath $root
try {
 $env:TMP=$env:TEMP=Join-Path $root 'temp'
 $env:PYTHONUTF8=$env:PYTHONDONTWRITEBYTECODE='1'
 $env:BLENDER_USER_RESOURCES=Join-Path $root 'temp/blender'
 $env:PIP_DISABLE_PIP_VERSION_CHECK='1'
 [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
 foreach ($dir in @('temp','temp/blender','tools/bin','tools/voice','logs','exports','projects','scenes','renders/character','renders/animation','assets/audio/cache','assets/materials','assets/environments','assets/expressions','assets/props','assets/clothing','renders/night/block','renders/night/proof','renders/night/frames','renders/night/patch','renders/night/stills',$DownloadCache)){
  [void][IO.Directory]::CreateDirectory($(if([IO.Path]::IsPathRooted($dir)){$dir}else{Join-Path $root $dir}))
 }
 $sources=Get-Content setup/downloads.json -Raw -Encoding UTF8 | ConvertFrom-Json
 $weights=Get-Content tools/voice/weights.json -Raw -Encoding UTF8 | ConvertFrom-Json
 function Assert-ToonHash($file,$hash) {
  if(!(Test-Path -LiteralPath $file -PathType Leaf) -or (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $hash){throw "Missing file or SHA256 mismatch: $file"}
 }
 function Get-ToonPackage([string]$name) {
  if($VerifyOnly){throw "Missing dependency: $name"}
  if($name -eq 'silero'){$url=$weights.source;$hash=$weights.sha256}
  else {$url=$sources.$name[0];$hash=$sources.$name[1]}
  if($url -notmatch '^https://'){throw 'Only HTTPS packages are allowed'}
  $file=Join-Path $DownloadCache ([Uri]::UnescapeDataString([IO.Path]::GetFileName($url)))
  if(!(Test-Path -LiteralPath $file)){
   Write-Host "Download $name"
   $partial="$file.$PID.part"
   Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $partial -MaximumRedirection 6
   Assert-ToonHash $partial $hash
   [IO.File]::Move($partial,$file)
  }
  Assert-ToonHash $file $hash
  return $file
 }
 function Expand-ToonPackage([string]$name) {
  $zip=Get-ToonPackage $name
  $dest=Join-Path $root ("temp/unpack-"+[guid]::NewGuid().ToString('N'))
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  [IO.Compression.ZipFile]::ExtractToDirectory($zip,$dest)
  return $dest
 }
 function Find-ToonTool($candidates,$name,$expected) {
  foreach($p in $candidates){
   if(!$p -or $p -match '\\Microsoft\\WindowsApps\\' -or !(Test-Path -LiteralPath $p -PathType Leaf)){continue}
   $message=if($name -eq 'python'){ & $p -c "import platform,struct;print(platform.python_version(),struct.calcsize('P')*8)" }
   else { & $p --version }
   if($LASTEXITCODE -eq 0 -and ($message -join ' ') -match $expected){return (Resolve-Path -LiteralPath $p).Path}
  }
 }
 function Get-ToonRelative($file) {
  if($file.StartsWith($root+'\',[StringComparison]::OrdinalIgnoreCase)){return $file.Substring($root.Length+1)}
  return $file
 }
 function Assert-ToonExit([string]$stage){if($LASTEXITCODE -ne 0){throw "$stage failed ($LASTEXITCODE)"}}
 $disk=[IO.DriveInfo]::new([IO.Path]::GetPathRoot($root))
 $free=[math]::Round($disk.AvailableFreeSpace/1GB,1)
 $ram=0;$gpu='unknown'
 try {
  $ram=[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1)
  $gpu=((Get-CimInstance Win32_VideoController).Name -join ', ')
 }catch{Write-Warning 'Hardware inventory unavailable'}
 $threads=[Environment]::ProcessorCount
 Write-Host "Windows x64, $threads threads, $ram GiB RAM, GPU $gpu, $free GiB free on project drive"
 if(!$VerifyOnly -and $free -lt 9 -and !(Test-Path tools/voice/cpu/Scripts/python.exe)){throw 'Use a checkout on a drive with at least 9 GiB free for installation.'}
 if($threads -le 4 -or $ram -lt 18){Write-Host 'Use FAST PREVIEW and one Eevee worker. Silero runs on CPU.'}
 $shell=Find-ToonTool @('tools/pwsh/pwsh.exe',(Get-Command pwsh.exe -ErrorAction SilentlyContinue).Source) 'pwsh' 'PowerShell 7\.6\.9(\s|$)'
 if(!$shell){
  $extracted=Expand-ToonPackage pwsh
  [IO.Directory]::Move($extracted,(Join-Path $root 'tools/pwsh'))
  $shell=(Resolve-Path tools/pwsh/pwsh.exe).Path
 }
 & $shell -NoProfile -Command 'if (-not [System.Runtime.Intrinsics.X86.Avx2]::IsSupported) {exit 2}'
 Assert-ToonExit 'AVX2 required for local speech'
 $pyLocal=Join-Path $root 'tools/python311/python.exe'
 $py=Find-ToonTool @($PythonPath,$pyLocal,(Get-Command python.exe -ErrorAction SilentlyContinue).Source,"$env:LOCALAPPDATA\Programs\Python\Python311\python.exe","$env:ProgramFiles\Python311\python.exe") 'python' '^3\.11\.9 64$'
 if(!$py){
  $exe=Get-ToonPackage python
  $opts='/quiet InstallAllUsers=0 TargetDir="'+(Split-Path $pyLocal)+'" PrependPath=0 Include_launcher=0 Include_test=0 Include_doc=0 Include_tcltk=0 Include_pip=1 Shortcuts=0 AssociateFiles=0'
  $proc=Start-Process -FilePath $exe -ArgumentList $opts -WindowStyle Hidden -Wait -PassThru
  if($proc.ExitCode -ne 0){throw "Python installer exit $($proc.ExitCode). Specify -PythonPath for an existing 3.11.9 x64."}
  $py=Find-ToonTool @($pyLocal) 'python' '^3\.11\.9 64$'
  if(!$py){throw 'Python 3.11.9 x64 not available'}
 }
 $bl=Find-ToonTool @($BlenderPath,'tools/blender/blender.exe',"$env:ProgramFiles\Blender Foundation\Blender 5.2\blender.exe",(Get-Command blender.exe -ErrorAction SilentlyContinue).Source) 'blender' '^Blender 5\.2\.1(\s|$)'
 if(!$bl){
  $extracted=Expand-ToonPackage blender
  [IO.Directory]::Move((Join-Path $extracted 'blender-5.2.1-windows-x64'),(Join-Path $root 'tools/blender'))
  $bl=(Resolve-Path tools/blender/blender.exe).Path
 }
 $bp=Join-Path (Split-Path $bl) '5.2/python/bin/python.exe'
 & $bp -B -c 'import numpy'
 Assert-ToonExit 'Blender embedded Python'
 if(!(Test-Path tools/bin/ffmpeg.exe) -or !(Test-Path tools/bin/ffprobe.exe)){
  $extracted=Expand-ToonPackage ffmpeg
  foreach($file in @('ffmpeg.exe','ffprobe.exe')){
   if(!(Test-Path "tools/bin/$file")){Copy-Item -LiteralPath "$extracted/ffmpeg-9.1-essentials_build/bin/$file" -Destination tools/bin}
  }
 }
 Assert-ToonHash tools/bin/ffmpeg.exe 'ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07'
 Assert-ToonHash tools/bin/ffprobe.exe 'df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08'
 if(!(Test-Path tools/rhubarb/rhubarb.exe)){
  $extracted=Expand-ToonPackage rhubarb
  [IO.Directory]::Move((Join-Path $extracted 'Rhubarb-Lip-Sync-1.14.0-Windows'),(Join-Path $root 'tools/rhubarb'))
 }
 Assert-ToonHash tools/rhubarb/rhubarb.exe '9e289c6b5939ef6b306a61e8105ec721fd8d52b3ce950d08891ea3cc7df5718d'
 & tools/rhubarb/rhubarb.exe --version
 Assert-ToonExit 'Rhubarb'
 $model=Join-Path 'tools/voice' $weights.file
 if(!(Test-Path -LiteralPath $model)){Copy-Item -LiteralPath (Get-ToonPackage silero) -Destination $model}
 Assert-ToonHash $model $weights.sha256
 $cpu='tools/voice/cpu/Scripts/python.exe'
 if(!(Test-Path $cpu)){
  if($VerifyOnly){throw 'Missing CPU venv'}
  & $py -m venv tools/voice/cpu
  Assert-ToonExit 'venv'
 }
 & $cpu -B setup/check_packages.py
 if($LASTEXITCODE -ne 0){
  if($VerifyOnly){throw 'Python package mismatch'}
  $wheel=Get-ToonPackage torch
  & $cpu -m pip --isolated install --disable-pip-version-check --no-cache-dir --no-deps --only-binary=:all: --require-hashes --index-url https://pypi.org/simple --find-links $DownloadCache -r setup/python.lock
  Assert-ToonExit 'Python packages'
 }
 & $cpu -B setup/check_packages.py
 Assert-ToonExit 'Pinned versions'
 & $cpu -m pip check
 Assert-ToonExit 'pip check'
 & $cpu -B -c "import torch,numpy; torch.set_num_threads(2); m=torch.jit.load('tools/voice/v5_cis_base_nostress.jit',map_location='cpu'); print('Silero CPU',torch.__version__)"
 Assert-ToonExit 'Silero CPU'
 foreach($file in Get-ChildItem assets/animations -File -Filter '*.blend'){
  $target=Join-Path 'scenes' $file.Name
  if(!(Test-Path -LiteralPath $target)){Copy-Item -LiteralPath $file.FullName -Destination $target}
 }
 $runtime=@{python=Get-ToonRelative $py;blender=Get-ToonRelative $bl;pwsh=Get-ToonRelative $shell}
 $runtime|ConvertTo-Json|Set-Content -Encoding utf8 -LiteralPath tools/runtime.json
 . "$root/scripts/activate.ps1"
 & $py -B setup/verify.py
 Assert-ToonExit 'Checkout'
 & $py -B director.py validate stories/tram_v2.json
 Assert-ToonExit 'V2 validation'
 Write-Host 'Ready. New terminal: . .\scripts\activate.ps1'
}finally{Pop-Location}

