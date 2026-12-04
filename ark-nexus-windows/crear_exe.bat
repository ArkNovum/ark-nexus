@echo off
setlocal
title Crear ARK NEXUS.exe
rem Genera una version portable (carpeta con ARK NEXUS.exe) usando PyInstaller. Necesita Python 3.9+ e internet.
cd /d "%~dp0"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo No encuentro Python. Instalalo desde https://www.python.org/downloads/
  pause
  exit /b 1
)
%PY% -m venv build-venv
call build-venv\Scripts\activate.bat
python -m pip install --upgrade pip -q
python -m pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --clean --windowed --name "ARK NEXUS" --icon assets\icon.ico --add-data "assets;assets" --add-data "plugins;plugins" run.py
echo.
echo Listo: carpeta dist\ARK NEXUS  (abre "ARK NEXUS.exe"). Puedes copiarla a donde quieras.
pause
