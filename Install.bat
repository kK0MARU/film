@echo off
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv || goto fail
)
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
.venv\Scripts\python.exe setup_models.py || goto fail
.venv\Scripts\python.exe stock.py || goto fail
.venv\Scripts\python.exe -c "import studio, kokoro_onnx" || goto fail
echo Installation complete.
if /I "%~1"=="auto" exit /b 0
echo Run Start.bat.
pause
exit /b 0
:fail
echo Installation failed. See the error above. Python 3.11 x64 is required.
if /I "%~1"=="auto" exit /b 1
pause
exit /b 1
