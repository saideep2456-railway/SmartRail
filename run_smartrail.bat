@echo off
setlocal
title SmartRail
cd /d "%~dp0"
set "URL=http://localhost:8501"
set "WSLPY=~/smartrail-venv/bin/python"

echo ============================================================
echo   SMART RAIL - Genetic Algorithm vs Firefly Algorithm
echo ============================================================
echo.

rem --- Already running? Just open the browser. ---
netstat -ano | findstr /c:":8501 " | findstr LISTENING >nul
if not errorlevel 1 (
    echo SmartRail is already running. Opening %URL%
    start "" "%URL%"
    exit /b 0
)

rem --- Already prepared in Ubuntu (WSL)? Use it. ---
where wsl.exe >nul 2>nul
if not errorlevel 1 (
    wsl.exe -- bash -c "%WSLPY% -c 'import streamlit, scipy, plotly, reportlab, matplotlib'" >nul 2>nul
    if not errorlevel 1 goto run_wsl
)

rem --- Windows Python ---
set "PY="
for %%V in (3.13 3.12 3.11) do (
    if not defined PY (
        py -%%V -c "print()" >nul 2>nul && set "PY=py -%%V"
    )
)
if not defined PY (
    python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo Python 3.11 or newer was not found. Install it from https://www.python.org and try again.
    goto failed
)
if not exist ".venv\Scripts\python.exe" (
    echo First start: creating a private Python environment...
    %PY% -m venv .venv || goto failed
)
if not exist ".venv\installed.txt" (
    echo First start: installing packages. This can take a few minutes...
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto failed
    echo done> ".venv\installed.txt"
)
".venv\Scripts\python.exe" -c "import numpy, pandas, scipy.stats, pyarrow, matplotlib.pyplot" >nul 2>nul
if errorlevel 1 goto blocked
echo Starting SmartRail. Keep this window open. Press Ctrl+C to stop.
".venv\Scripts\python.exe" -m streamlit run app.py --server.port 8501
goto end

:blocked
echo.
echo Windows could not load the scientific packages. This usually means that
echo Smart App Control is on. SmartRail will use Ubuntu (WSL) instead.
where wsl.exe >nul 2>nul || goto no_wsl
wsl.exe -- bash -c "python3 -m venv ~/smartrail-venv && %WSLPY% -m pip install --disable-pip-version-check -r requirements.txt" || goto no_wsl

:run_wsl
echo Starting SmartRail in Ubuntu (WSL). Keep this window open. Press Ctrl+C to stop.
echo The browser opens in a few seconds: %URL%
start "" /min cmd /c "ping -n 8 127.0.0.1 >nul & start %URL%"
wsl.exe -- bash -c "%WSLPY% -m streamlit run app.py --server.port 8501 --server.headless true"
goto end

:no_wsl
echo Ubuntu (WSL) is not ready on this computer. See "Windows blocks the packages" in README.md.

:failed
echo.
echo SmartRail could not start.
pause
exit /b 1

:end
endlocal
