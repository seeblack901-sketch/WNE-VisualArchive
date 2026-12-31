@echo off
setlocal
cd /d "%~dp0"
echo === Docker container ===
docker compose ps
echo.
echo === Health ===
curl -fsS http://127.0.0.1:18904/health
echo.
echo.
echo === System status ===
curl -fsS http://127.0.0.1:18904/api/system/status
echo.
endlocal
