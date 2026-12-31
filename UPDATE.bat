@echo off
setlocal
cd /d "%~dp0"
echo === Pull, rebuild, restart ===
git pull || goto :fail
docker compose up -d --build || goto :fail
timeout /t 5 /nobreak >nul
curl -fsS http://127.0.0.1:18904/health
echo.
echo Update complete.
endlocal
exit /b 0
:fail
echo UPDATE FAILED
exit /b 1
