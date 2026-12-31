@echo off
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0"
call Install.bat auto || goto fail
.venv\Scripts\python.exe -u project.py || goto fail
start "" "%~dp0output"
exit /b 0
:fail
pause
exit /b 1
