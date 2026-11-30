@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Data-Scope Launcher

set "PORT=8501"
set "URL=http://localhost:%PORT%"

if not exist ".venv\Scripts\streamlit.exe" (
    echo [ERROR] Could not find .venv\Scripts\streamlit.exe
    echo         Looked in: %CD%
    echo.
    echo Create the environment first, then run this file again:
    echo     py -3.11 -m venv .venv
    echo     .venv\Scripts\python.exe -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

REM ---------------------------------------------------------------------
REM An older server left running keeps serving the code it loaded when it
REM started - Streamlit does not reload changed style files - and it holds
REM the port, so a new launch fails while the browser shows the OLD app.
REM Detect it and offer to restart it with the latest code.
REM ---------------------------------------------------------------------
set "OLDPIDS="
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /C:":%PORT% " ^| findstr LISTENING') do (
    set "OLDPIDS=!OLDPIDS! %%P"
)
if defined OLDPIDS (
    echo ============================================================
    echo  An older Data-Scope server is already running on port %PORT%.
    echo  It is still serving the code it loaded when it started,
    echo  so recent changes will NOT appear until it is restarted.
    echo ============================================================
    echo.
    choice /C YN /N /M "Restart it now with the latest code? [Y/N] "
    if errorlevel 2 (
        echo Keeping the running server. Opening it in your browser.
        start "" "%URL%"
        exit /b 0
    )
    echo Stopping the old server...
    for %%P in (!OLDPIDS!) do taskkill /PID %%P /F /T >nul 2>&1
    timeout /t 2 /nobreak >nul
    echo Done.
    echo.
)

echo ============================================================
echo  DATA-SCOPE  -  local dataset intelligence
echo ============================================================
echo.
echo Starting the local server. First launch takes 10-20 seconds
echo while pandas and pyarrow load.
echo.
echo Your browser opens by itself once the server is ready.
echo If it does not, open this address manually:  %URL%
echo.
echo Keep THIS WINDOW OPEN while you use the app.
echo Press Ctrl+C here to stop it.
echo ------------------------------------------------------------
echo.

REM Open the browser only once the port actually accepts a connection.
start "" /b powershell -NoProfile -WindowStyle Hidden -Command ^
 "for ($i = 0; $i -lt 120; $i++) { try { $c = New-Object Net.Sockets.TcpClient; $c.Connect('127.0.0.1', %PORT%); $c.Close(); Start-Process '%URL%'; break } catch { Start-Sleep -Milliseconds 500 } }"

REM headless=true stops Streamlit opening its own tab and skips the
REM first-run e-mail prompt, which can otherwise block startup.
".venv\Scripts\streamlit.exe" run app.py ^
 --server.port %PORT% ^
 --server.address 127.0.0.1 ^
 --server.maxUploadSize 5 ^
 --server.headless true

set "EXITCODE=%ERRORLEVEL%"
echo.
echo ------------------------------------------------------------
if not "%EXITCODE%"=="0" (
    echo Data-Scope exited with error code %EXITCODE%.
    echo Read the message above this line - it names the cause.
) else (
    echo Data-Scope has stopped.
)
echo ------------------------------------------------------------
pause
endlocal
