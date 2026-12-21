@echo off
cd /d "%~dp0"
echo Installing Just Dance Video Converter...
py -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo ERROR: The installation failed. Check that Python 3.9 or newer is installed.
    pause
    exit /b 1
)
echo.
where ffmpeg >nul 2>nul || echo WARNING: FFmpeg was not found in PATH. Get it from https://www.gyan.dev/ffmpeg/builds/
echo Done. Start the program with run.bat
pause
