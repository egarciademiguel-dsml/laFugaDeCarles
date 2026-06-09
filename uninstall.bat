@echo off
REM Double-click to uninstall "La Fuga de Carles".
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall.ps1" %*
echo.
pause
