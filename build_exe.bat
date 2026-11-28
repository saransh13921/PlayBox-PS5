@echo off
cd /d "%~dp0"
if not exist .venv ( py -3 -m venv .venv )
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python tools\make_icon.py
.venv\Scripts\pyinstaller --noconfirm --windowed --name PlayBox --icon ui\logo.ico --add-data "ui;ui" main.py
echo.
echo Done: dist\PlayBox\PlayBox.exe
pause
