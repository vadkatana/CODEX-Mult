@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0review-studio-v2.ps1" -SourceRoot "%~1" -Phase2 -Vision
if errorlevel 1 (
  echo Review stopped. See the first error above.
  pause
  exit /b 1
)
