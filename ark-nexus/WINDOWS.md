# Compilar ARK NEXUS para Windows con GitHub Actions

El repositorio compila la aplicación en un runner Windows de GitHub Actions. No hace falta subir un archivo `.spec` ni instalar Python en el equipo que ejecutará la aplicación.

## Preparar el repositorio

1. Extrae este ZIP.
2. Sube el contenido de la carpeta `ark-nexus` a un repositorio de GitHub. Conserva la carpeta oculta `.github/workflows`.
3. En GitHub, abre **Actions → Build Windows → Run workflow**.
4. Cuando termine la ejecución, abre sus artefactos y descarga `ARK-NEXUS-Windows-x64`.
5. Extrae el ZIP descargado y ejecuta `ARK NEXUS.exe`. Mantén junta la carpeta `_internal` con el ejecutable.

El flujo también se ejecuta al subir una etiqueta cuyo nombre empiece con `v` (por ejemplo, `v1.0.0`). En ese caso, adjunta el ZIP a una versión de GitHub. Los artefactos de ejecuciones manuales se conservan 30 días.

## Dependencias y salida

GitHub instala Python 3.12 y las dependencias indicadas en `requirements-build.txt`; después compila con PyInstaller desde la línea de comandos. La salida portable queda en `dist/ARK-NEXUS-Windows-x64.zip`.

La compilación debe ejecutarse en Windows para generar el ejecutable de Windows. El flujo usa `windows-latest` y no requiere un archivo `.spec`.
