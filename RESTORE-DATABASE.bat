@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" ( echo Usage: RESTORE-DATABASE.bat backups\archive-FILE.sqlite3 & exit /b 1 )
if not exist "%~1" ( echo File not found: %~1 & exit /b 1 )
echo Stopping container...
docker compose stop
echo Copying %~1 into data volume...
docker cp "%~1" wne-visarchive:/app/data/archive.sqlite3.restore 2>nul
docker compose start
docker exec wne-visarchive sh -c "rm -f /app/data/archive.sqlite3-wal /app/data/archive.sqlite3-shm && cp /app/data/archive.sqlite3.restore /app/data/archive.sqlite3 && chown 10001:10001 /app/data/archive.sqlite3 && rm /app/data/archive.sqlite3.restore"
docker compose restart
echo Restore complete.
endlocal
