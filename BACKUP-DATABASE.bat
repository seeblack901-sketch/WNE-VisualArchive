@echo off
setlocal
cd /d "%~dp0"
if not exist backups mkdir backups
for /f "tokens=1-4 delims=/ " %%a in ("%date%") do set D=%%d%%b%%c
set T=%time:~0,2%%time:~3,2%%time:~6,2%
set T=%T: =0%
docker exec wne-visarchive python -c "import sqlite3; c=sqlite3.connect('/app/data/archive.sqlite3'); c.execute('PRAGMA wal_checkpoint(TRUNCATE)'); c.close()" >nul 2>&1
docker cp wne-visarchive:/app/data/archive.sqlite3 "backups\archive-%D%-%T%.sqlite3"
if errorlevel 1 ( echo BACKUP FAILED & exit /b 1 )
echo Backed up to backups\archive-%D%-%T%.sqlite3
endlocal
