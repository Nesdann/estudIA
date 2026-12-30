@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0iniciar.ps1"
set "RESULT=%ERRORLEVEL%"
echo.
if not "%RESULT%"=="0" echo No se pudo iniciar estudIA. Revisa el mensaje anterior.
pause
exit /b %RESULT%
