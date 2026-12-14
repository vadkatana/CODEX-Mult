@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
set "TF_TRANSFER_ROOT=%~1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch.ps1"
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo Проверьте сообщения выше и отчёт о комплектности.
pause
exit /b %RESULT%
