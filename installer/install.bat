@echo off
rem PicoHumanInterface installer launcher.
rem Double-click this file. It runs install.ps1 with PowerShell.

setlocal
cd /d "%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
set EXITCODE=%ERRORLEVEL%

echo.
if not "%EXITCODE%"=="0" (
    echo Installation failed with exit code %EXITCODE%.
) else (
    echo Installation finished.
)
echo.
pause
exit /b %EXITCODE%
