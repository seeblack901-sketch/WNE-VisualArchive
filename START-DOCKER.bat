@echo off
setlocal
cd /d "%~dp0"
echo === WNE Visual Archive - START (Docker) ===
docker compose up -d --build
if errorlevel 1 ( echo START FAILED & exit /b 1 )
echo.
echo Container: wne-visarchive   URL: http://127.0.0.1:18904
echo Health:    http://127.0.0.1:18904/health
echo Status:    STATUS.bat
endlocal
