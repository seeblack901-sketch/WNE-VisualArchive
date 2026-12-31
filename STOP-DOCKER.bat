@echo off
setlocal
cd /d "%~dp0"
docker compose stop
echo Stopped wne-visarchive (data volume preserved).
endlocal
