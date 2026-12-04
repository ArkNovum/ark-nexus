@echo off
setlocal
title Instalador de ARK NEXUS
echo ==========================================
echo   Instalando ARK NEXUS para Windows
echo ==========================================
echo.

set "SRC=%~dp0"
set "DEST=%LOCALAPPDATA%\ARK-NEXUS"

rem --- 1) Buscar Python (3.9 o superior)
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo No encuentro Python en este equipo.
  echo Instalalo desde https://www.python.org/downloads/ y marca la casilla
  echo "Add python.exe to PATH" durante la instalacion. Luego ejecuta este archivo otra vez.
  echo.
  pause
  exit /b 1
)
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
if errorlevel 1 (
  echo Tu Python es muy antiguo o no funciona. Instala Python 3.9 o superior desde https://www.python.org/downloads/
  echo.
  pause
  exit /b 1
)

rem --- 2) Copiar la app (tus datos y ajustes NO se tocan)
echo Copiando archivos...
if exist "%DEST%\app" rmdir /s /q "%DEST%\app"
mkdir "%DEST%\app" >nul 2>nul
xcopy /e /i /y /q "%SRC%ark_nexus" "%DEST%\app\ark_nexus" >nul
xcopy /e /i /y /q "%SRC%assets" "%DEST%\app\assets" >nul
xcopy /e /i /y /q "%SRC%plugins" "%DEST%\app\plugins" >nul
copy /y "%SRC%run.py" "%DEST%\app\" >nul
copy /y "%SRC%requirements.txt" "%DEST%\app\" >nul
for /d /r "%DEST%\app" %%d in (__pycache__) do @if exist "%%d" rmdir /s /q "%%d"

rem --- 3) Entorno de Python propio (necesita internet esta unica vez)
if not exist "%DEST%\venv\Scripts\python.exe" (
  echo Creando entorno de Python...
  %PY% -m venv "%DEST%\venv"
  if errorlevel 1 (
    echo No pude crear el entorno de Python.
    pause
    exit /b 1
  )
)
echo Instalando componentes (puede tardar unos minutos)...
"%DEST%\venv\Scripts\python.exe" -m pip install --upgrade pip -q
"%DEST%\venv\Scripts\python.exe" -m pip install -r "%DEST%\app\requirements.txt"
if errorlevel 1 (
  echo.
  echo Fallo la instalacion de componentes. Revisa tu conexion a internet y vuelve a ejecutar este archivo.
  pause
  exit /b 1
)

rem --- 4) Accesos directos (escritorio y menu Inicio)
powershell -NoProfile -ExecutionPolicy Bypass -File "%SRC%crear_accesos.ps1" -Dest "%DEST%"

echo.
echo Listo. Ya tienes el icono "ARK NEXUS" en tu escritorio y en el menu Inicio.
echo.
pause
