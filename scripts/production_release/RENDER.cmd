@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0runtime\start.ps1" "%~1"
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo Render stopped. See the messages above. Finished frames are preserved.
pause
exit /b %RESULT%
