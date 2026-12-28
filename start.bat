@echo off
rem Starts Promptreel in the background (no console window stays open) and replaces any earlier copy.
cd /d "%~dp0"
set PYTHONPATH=%~dp0src
set PYW=pythonw
where pythonw >nul 2>nul || set PYW=pyw
start "" %PYW% -m promptreel serve --port 8770
echo Promptreel is starting at http://127.0.0.1:8770/
timeout /t 3 >nul
