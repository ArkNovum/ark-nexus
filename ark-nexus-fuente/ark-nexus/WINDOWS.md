# Compilar ARK NEXUS para Windows con GitHub Actions

El repositorio compila la aplicación en un runner Windows de GitHub Actions. No hace falta Python ni archivos `.spec`, ni en tu equipo ni en el del cliente.

## Preparar el repositorio

1. Extrae el ZIP del código fuente.
2. Sube **todo el contenido de la carpeta extraída** a un repositorio de GitHub: debe quedar `.github/workflows` junto a la carpeta `ark-nexus`. Conserva la carpeta oculta `.github`.
3. En GitHub, abre **Actions → Build Windows → Run workflow**.
4. Al terminar, descarga los artefactos de la ejecución:
   - `ARK-NEXUS-Setup`: instalador `ARK-NEXUS-Setup-<versión>.exe` con asistente (es lo que entregas al cliente). No pide permisos de administrador y crea los accesos directos.
   - `ARK-NEXUS-Windows-x64`: versión portable en ZIP. Extrae y ejecuta `ARK NEXUS.exe`; mantén junta la carpeta `_internal`.

También se ejecuta al subir una etiqueta que empiece con `v` (por ejemplo `v1.2.0`): adjunta el instalador y el ZIP a una versión de GitHub. Los artefactos de ejecuciones manuales se conservan 30 días.

## Qué hace el flujo

1. Instala Python 3.12 y las dependencias de `requirements-build.txt`.
2. Ejecuta las pruebas del núcleo en Windows (si alguna falla, queda visible en el registro pero no detiene la compilación).
3. Compila con PyInstaller (con el icono de la app).
4. Empaqueta la versión portable y crea el instalador con Inno Setup. Si el instalador fallara, la versión portable se publica igualmente.

## Dónde guarda ARK NEXUS sus datos en Windows

| Qué | Dónde |
|---|---|
| Perfiles y reportes | `C:\Users\TU_USUARIO\ARK-NEXUS` (o la carpeta que elijas) |
| Ajustes | `%APPDATA%\ARK NEXUS` |
| Registro de errores | `%LOCALAPPDATA%\ARK NEXUS\error.log` |

Desinstalar la app no borra tus datos.

La compilación debe ejecutarse en Windows para generar el ejecutable de Windows. El flujo usa `windows-latest`.
