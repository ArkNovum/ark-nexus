# ARK NEXUS para Windows

## Crear el paquete con GitHub Actions

1. Sube este proyecto a un repositorio de GitHub.
2. Abre **Actions → Build Windows → Run workflow** para generar una compilación de prueba.
3. Descarga `ARK-NEXUS-Windows-x64.zip` desde los artefactos de la ejecución. Los artefactos manuales se conservan 30 días.
4. Para crear una versión descargable permanente, publica una etiqueta: `git tag v1.2.0` y `git push origin v1.2.0`. El flujo adjunta el ZIP a la versión de GitHub.

El flujo instala los requisitos, ejecuta las pruebas y empaqueta una aplicación portable de 64 bits. No instala Python en el computador de quien la usa.

Para compilarla manualmente en Windows con Python 3.12, abre una terminal en la carpeta del proyecto, ejecuta `python -m pip install -r requirements-build.txt` y después `build_windows.bat`. El script genera la aplicación portable en `dist/ARK NEXUS/` sin necesitar archivos `.spec`.

## Abrir la app

1. Extrae el ZIP completo en una carpeta.
2. Ejecuta `ARK NEXUS.exe`.
3. Mantén juntos el ejecutable y la carpeta `_internal`; el ejecutable necesita esos archivos para abrir.

La carpeta de datos inicial es `Documentos\ARK-NEXUS`. Los ajustes se guardan en `%APPDATA%\ARK NEXUS` y el registro de errores en `%LOCALAPPDATA%\ARK NEXUS`. Ollama sigue siendo opcional y se instala por separado para usar el asistente local.

## Distribución pública

El paquete de GitHub no está firmado digitalmente; Windows puede mostrar una advertencia de SmartScreen. Para vender o distribuir ampliamente el instalador conviene firmar el ejecutable con un certificado Authenticode y publicar una política de privacidad clara. El historial interno de la app no es una auditoría certificada y el reporte Excel no sustituye formatos oficiales de la DIAN.
