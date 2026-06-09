@echo off
REM Double-click to build and install "La Fuga de Carles" with a desktop shortcut.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
echo.
pause
