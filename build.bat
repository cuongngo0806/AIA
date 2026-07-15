@echo off
REM Build AIA.exe with PyInstaller
cd /d "%~dp0"

pip install pyinstaller

pyinstaller --noconfirm --onefile --windowed ^
    --name AIA ^
    --add-data "config.default.json;." ^
    main.py

REM Copy default config next to exe
copy /Y config.default.json dist\

echo.
echo Build done: dist\AIA.exe
pause
