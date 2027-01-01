@echo off
rem Eidolon Core - Eidolon Core Technologies (ECT)
rem Retirer le panneau Pixy du lancement automatique, sans modifier la connexion.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0disable-camera-panel.ps1"
set "eidolon_camera_result=%ERRORLEVEL%"
echo.
pause
exit /b %eidolon_camera_result%
