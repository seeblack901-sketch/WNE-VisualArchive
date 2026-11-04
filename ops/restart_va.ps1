
$p = Get-NetTCPConnection -LocalPort 18904 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($p) { Stop-Process -Id $p.OwningProcess -Force }
Start-Sleep 3
Start-Process -FilePath 'C:\Users\skylerdt\AppData\Local\Programs\Python\Python312\python.exe' -ArgumentList '-m','uvicorn','app:app','--host','127.0.0.1','--port','18904' -WorkingDirectory 'M:\WNE\.VISUAL ARCHIVE\WNE_Visual_Archive_v2.7\WNE_Visual_Archive_v2.7' -WindowStyle Hidden
Start-Sleep 9
