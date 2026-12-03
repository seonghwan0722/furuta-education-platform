@echo off
cd /d "%~dp0"
if not exist "node_modules\electron\dist\electron.exe" (
  echo Electron is missing. Run npm.cmd install in this folder first.
  pause
  exit /b 1
)
start "Pendulum Studio rev22" "node_modules\electron\dist\electron.exe" "%~dp0."
