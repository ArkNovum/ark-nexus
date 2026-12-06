@echo off
setlocal
cd /d "%~dp0"

python -m PyInstaller --noconfirm --clean --windowed --name "ARK NEXUS" --icon "assets\icon.ico" --add-data "assets;assets" --add-data "plugins;plugins" --collect-all PySide6 --collect-all shiboken6 --collect-all openpyxl run.py
if errorlevel 1 exit /b %errorlevel%

if not exist "dist\ARK NEXUS\ARK NEXUS.exe" (
    echo No se genero dist\ARK NEXUS\ARK NEXUS.exe
    exit /b 1
)

echo Compilacion terminada: dist\ARK NEXUS\ARK NEXUS.exe
