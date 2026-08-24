@echo off
rem Start the local app with a visible log — useful when something is wrong.
cd /d "%~dp0"
python run.pyw --console %*
pause
