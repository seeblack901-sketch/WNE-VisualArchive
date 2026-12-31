@echo off
setlocal
cd /d "%~dp0"
docker compose restart
docker compose ps
endlocal
