@echo off
setlocal DisableDelayedExpansion
type nul > "%~dp0STOP"
echo A stop has been requested after the current frame. The next launch resumes the release.
pause
