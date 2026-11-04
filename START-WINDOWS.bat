@echo off
setlocal
cd /d "%~dp0"
echo.
echo ==============================================
echo  VISUAL ARCHIVE 2.9 - SAFE START
echo ==============================================
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")
%PY% --version >nul 2>nul
if errorlevel 1 (echo Python 3.10+ is required. & pause & exit /b 1)
%PY% -c "import socket,sys;s=socket.socket();r=s.connect_ex(('127.0.0.1',18904));s.close();sys.exit(1 if r==0 else 0)"
if errorlevel 1 (
 echo.
 echo ERROR: Port 18904 is already occupied. This may be an OLD WNE server.
 echo Stop the existing WNE terminal with Ctrl+C before launching another version.
 echo To identify it run: powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 18904 -State Listen"
 echo No second server was started. Your files are unchanged.
 pause
 exit /b 2
)
if not exist ".venv\Scripts\python.exe" (
 echo Creating Python environment...
 %PY% -m venv .venv
 if errorlevel 1 (echo Environment creation failed. & pause & exit /b 1)
)
".venv\Scripts\python.exe" -c "import fastapi,uvicorn,PIL,multipart,httpx" >nul 2>nul
if errorlevel 1 (
 echo Installing required packages...
 ".venv\Scripts\python.exe" -m pip install -r requirements.txt
 if errorlevel 1 (echo Dependency installation failed. & pause & exit /b 1)
)
echo.
echo WNE 2.9 starting at http://127.0.0.1:18904
echo Check running version at http://127.0.0.1:18904/api/system/status
echo Link health at http://127.0.0.1:18904/api/link-registry
echo Provider health at http://127.0.0.1:18904/api/providers/health
echo Stop with Ctrl+C before starting another version.
".venv\Scripts\python.exe" -m uvicorn app:app --host 127.0.0.1 --port 18904
pause
