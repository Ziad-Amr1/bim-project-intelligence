@echo off
setlocal
REM REKA Launcher launcher (source checkout mode).
REM Never closes an existing REKA session; the launcher itself tracks child processes.

set "HERE=%~dp0"
set "ROOT=%HERE%.."

if exist "%ROOT%\.venv\Scripts\pythonw.exe" (
  start "" "%ROOT%\.venv\Scripts\pythonw.exe" "%HERE%reka_launcher.py" %*
  exit /b 0
)

where pythonw >nul 2>nul
if %ERRORLEVEL%==0 (
  start "" pythonw "%HERE%reka_launcher.py" %*
  exit /b 0
)

echo REKA Launcher needs Python installed to run in source-checkout mode.
echo If you downloaded the portable package, double-click REKA-Launcher.exe instead.
pause
exit /b 1
