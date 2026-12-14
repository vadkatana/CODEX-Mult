@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0runtime\start.ps1" -CheckFrames -RootPath "%~1"
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo Verification failed. See the messages above.
pause
exit /b %RESULT%
