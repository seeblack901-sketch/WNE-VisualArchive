$ErrorActionPreference = 'Stop'
$base = 'http://127.0.0.1:18904'
$health = Invoke-RestMethod "$base/health"
if ($health.status -ne 'ok' -or $health.app_id -ne 'wne-visual-archive') { throw 'Health mismatch' }
$caps = Invoke-RestMethod "$base/capabilities"
if ($caps.schema -ne 'wne.capabilities.v1') { throw 'Capabilities mismatch' }
Invoke-RestMethod "$base/api/integrity/provenance?limit=10" | Out-Null
Invoke-RestMethod "$base/api/integrity/duplicates?limit=10" | Out-Null
Write-Host 'Visual Archive 2.4 read-only handshake PASS'
