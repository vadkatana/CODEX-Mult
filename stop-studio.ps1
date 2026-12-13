$ErrorActionPreference = 'Stop'
$url = 'http://127.0.0.1:7865/api'
$health = Invoke-RestMethod "$url/health" -TimeoutSec 3
if ($health.app -ne 'toon-factory-studio') { throw 'Port 7865 does not belong to Studio.' }
Invoke-RestMethod "$url/stop" -Method Post -Headers @{'X-Toon-Studio'='1'} -ContentType 'application/json' -Body '{}' | Out-Null
Write-Host 'Closing Studio. Queued and running jobs continue independently.'
