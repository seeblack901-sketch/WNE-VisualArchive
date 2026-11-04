$ErrorActionPreference = 'Stop'
$base = 'http://127.0.0.1:18904'
$h = Invoke-RestMethod "$base/health"
if ($h.status -ne 'ok' -or $h.version -ne '2.5.0') { throw "Wrong server version or unhealthy: $($h | ConvertTo-Json -Compress)" }
$c = Invoke-RestMethod "$base/capabilities"
$s = Invoke-RestMethod "$base/api/integrity/summary"
Write-Host "Visual Archive $($h.version) healthy; total assets $($s.total_assets)"
Write-Host 'Cache rebuild is deliberately not triggered by this read-only smoke test.'
