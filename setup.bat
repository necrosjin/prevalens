@echo off
rem Installs or repairs Prevalens: Python environment, desktop app packages, the built pages,
rem the "Prevalens" shortcut and the daily backup task. Safe to run again; your data is never touched.
setlocal
cd /d "%~dp0"

echo [1/5] Python environment
if not exist ".venv\Scripts\python.exe" (
  rem Python 3.12 or newer, through the Python launcher that python.org's installer adds.
  py -3.12 -m venv .venv 2>nul || py -3.13 -m venv .venv 2>nul || py -3 -m venv .venv || goto :fail
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto :fail

echo [2/5] Desktop app packages
pushd desktop
call npm install --no-fund --no-audit || goto :failpop
if not exist "node_modules\electron\dist\electron.exe" (
  node node_modules\electron\install.js || goto :failpop
)

echo [3/5] Building the pages
call npm run build || goto :failpop
popd

echo [4/5] Shortcut
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0desktop\build\make_shortcut.ps1" || goto :fail

echo [5/5] Daily backup (Task Scheduler; off-site copies are optional, see README.md)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0register_backup_task.ps1" || goto :fail

echo.
echo Prevalens is ready. Double-click the "Prevalens" shortcut, or run "Start Prevalens.bat".
echo To connect Claude Desktop: .venv\Scripts\python.exe register_mcp.py
pause
exit /b 0

:failpop
popd
:fail
echo.
echo Setup stopped because of the error above.
pause
exit /b 1
