@echo off
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto install
if not exist "kokoro-v1.0.onnx" goto install
if not exist "voices-v1.0.bin" goto install
.venv\Scripts\python.exe -c "import studio, kokoro_onnx" >nul 2>nul
if errorlevel 1 goto install
goto start
:install
call Install.bat auto || goto fail
:start
.venv\Scripts\python.exe studio.py || goto fail
exit /b 0
:fail
pause
exit /b 1
