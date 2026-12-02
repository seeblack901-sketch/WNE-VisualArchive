# WNE Visual Archive — Docker build/run (loopback-only by default)
# Requires Docker Desktop. Run from M:\WNE\Visual_Archive
@echo off
setlocal
cd /d "%~dp0"
if not exist "data" mkdir "data"
if not exist "data\originals" mkdir "data\originals"
if not exist "data\thumbs" mkdir "data\thumbs"
if not exist "data\display_variants" mkdir "data\display_variants"
docker compose up -d --build
if errorlevel 1 ( echo BUILD FAILED & exit /b 1 )
echo.
echo Visual Archive is starting on http://127.0.0.1:18904
echo Health: http://127.0.0.1:18904/health
echo Logs:   docker compose logs -f wne-visarchive
echo Stop:   docker compose down
endlocal
