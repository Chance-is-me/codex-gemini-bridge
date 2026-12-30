@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
if not exist "runtime\python.exe" (
  echo Extract the complete ZIP before running this file.
  pause
  exit /b 1
)
"runtime\python.exe" -I -X utf8 -B "windows\setup.py" install
set "result=%errorlevel%"
echo.
pause
exit /b %result%
