@echo off
setlocal
title Desinstalar ARK NEXUS
set "DEST=%LOCALAPPDATA%\ARK-NEXUS"
echo Se quitara ARK NEXUS de este equipo.
echo Tus datos (la carpeta que elegiste, por defecto Documentos\ARK-NEXUS) y tus ajustes NO se borran.
echo.
pause
if exist "%DEST%\app" rmdir /s /q "%DEST%\app"
if exist "%DEST%\venv" rmdir /s /q "%DEST%\venv"
powershell -NoProfile -ExecutionPolicy Bypass -Command "foreach($d in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))){ Remove-Item (Join-Path $d 'ARK NEXUS.lnk') -ErrorAction SilentlyContinue }"
echo.
echo Listo.
pause
