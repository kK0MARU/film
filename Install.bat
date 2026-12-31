@echo off
cd /d "%~dp0"
py -3.11 -m venv .venv || goto fail
.venv\Scripts\python.exe -m pip install kokoro-onnx soundfile imageio-ffmpeg || goto fail
.venv\Scripts\python.exe setup_models.py || goto fail
echo Installation complete. Run Start.bat.
pause
exit /b 0
:fail
echo Installation failed. Install Python 3.11 x64 and retry.
pause
exit /b 1
