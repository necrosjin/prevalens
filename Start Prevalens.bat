@echo off
rem One-click start for Prevalens.
rem The "Prevalens" shortcut that setup.bat makes does the same without flashing this window.
set "DESKTOP=%~dp0desktop"
if not exist "%DESKTOP%\node_modules\electron\dist\electron.exe" (
  echo Prevalens is not installed yet. Run setup.bat in this folder first.
  pause
  exit /b 1
)
if not exist "%DESKTOP%\dist\index.html" (
  echo The app pages have not been built yet. Run setup.bat in this folder first.
  pause
  exit /b 1
)
start "" "%DESKTOP%\node_modules\electron\dist\electron.exe" "%DESKTOP%"
