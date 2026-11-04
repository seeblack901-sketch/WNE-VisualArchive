# WNE Visual Archive - supervised launcher.
#
# The service died silently once during the 2026-11-04 rebuild session:
# no listener on 18904, process gone, no log, no trace. This script keeps it
# alive and records everything it does.
#
# Usage:
#   Start-VisualArchive.bat            (normal start, stays in the foreground)
#   Start-VisualArchive.bat -Watch     (restart automatically if it dies)
#
# Stop: Ctrl+C, or Stop-Process on the port.

@echo off
setlocal
set "APP_DIR=M:\WNE\.VISUAL ARCHIVE\WNE_Visual_Archive_v2.7\WNE_Visual_Archive_v2.7"
set "LOG_DIR=C:\Users\skylerdt\Documents\Default Project\60-LOGS"
set "LOG=%LOG_DIR%\visual-archive.log"
set "PY=C:\Users\skylerdt\AppData\Local\Programs\Python\Python312\python.exe"

if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

echo [%DATE% %TIME%] launcher start >> "%LOG%"

rem Free the port if something is still holding it.
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":18904" ^| findstr LISTENING') do (
  echo [%DATE% %TIME%] freeing port 18904 from PID %%p >> "%LOG%"
  taskkill /F /PID %%p >> "%LOG%" 2>&1
)

if "%~1"=="-Watch" goto :watch

echo [%DATE% %TIME%] starting uvicorn (foreground) >> "%LOG%"
cd /d "%APP_DIR%"
"%PY%" -m uvicorn app:app --host 127.0.0.1 --port 18904 2>> "%LOG%"
echo [%DATE% %TIME%] uvicorn exited with %ERRORLEVEL% >> "%LOG%"
goto :eof

:watch
echo [%DATE% %TIME%] watch mode: restarting on exit >> "%LOG%"
:loop
cd /d "%APP_DIR%"
"%PY%" -m uvicorn app:app --host 127.0.0.1 --port 18904 >> "%LOG%" 2>&1
echo [%DATE% %TIME%] uvicorn exited with %ERRORLEVEL% - restarting in 5s >> "%LOG%"
timeout /t 5 /nobreak > nul
goto :loop
