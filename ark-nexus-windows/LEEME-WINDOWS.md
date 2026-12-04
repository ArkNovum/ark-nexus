# ARK NEXUS para Windows

Es el mismo programa que en Linux: mismas pantallas, mismo reporte en Excel, mismo asistente de IA.

## Instalar
1. Necesitas **Windows 10 u 11** y **Python 3.9 o superior** (https://www.python.org/downloads/ — marca «Add python.exe to PATH» al instalarlo).
2. Descomprime esta carpeta y haz doble clic en **`instalar.bat`**. Necesita internet esta única vez para bajar los componentes.
   - Si Windows muestra «Windows protegió su PC», pulsa «Más información» → «Ejecutar de todas formas».
3. Al terminar tendrás el icono **ARK NEXUS** en el escritorio y en el menú Inicio.

## Dónde se guarda todo
- Tus datos y reportes: la carpeta que elijas en el asistente de inicio (por defecto `Documentos\ARK-NEXUS`). Allí queda cada perfil (`*.nexus.db`) y la subcarpeta `Reportes` con el Excel.
- Ajustes: `%APPDATA%\ARK-NEXUS\settings.json`
- Programa instalado y registro de errores (`error.log`): `%LOCALAPPDATA%\ARK-NEXUS`

## Reporte en Excel
Funciona igual que en Linux. Una diferencia propia de Windows: si tienes abierto el reporte en Excel, Windows no deja sobrescribirlo. La actualización automática simplemente espera al siguiente cambio; al generarlo a mano, la app te avisa que lo cierres.

## Asistente de IA (opcional)
Instala Ollama para Windows (https://ollama.com/download), ábrelo y descarga un modelo, por ejemplo en una terminal:
`ollama pull qwen3:4b-instruct-2507-q4_K_M`
Luego en ARK NEXUS: Ajustes → Asistente de IA local → Buscar modelos → elegirlo → Guardar IA.

## Actualizar a una versión nueva
Descomprime la versión nueva y vuelve a ejecutar `instalar.bat`. Tus datos y ajustes no se tocan.

## Desinstalar
Ejecuta `desinstalar.bat`. No borra tus datos ni tus ajustes.

## Versión portable (.exe), opcional
Ejecuta `crear_exe.bat`: genera la carpeta `dist\ARK NEXUS` con `ARK NEXUS.exe`, que puedes copiar a otro equipo sin instalar Python.

## Si algo falla
Abre `%LOCALAPPDATA%\ARK-NEXUS\error.log` y revisa las últimas líneas (o envíalas para pedir ayuda).

## Crear el .exe sin tener Windows (GitHub)
El proyecto incluye `.github/workflows/build-windows.yml`. Si lo subes a un repositorio de GitHub (puede ser privado), GitHub compila el `.exe` en un Windows real y lo prueba:
1. Crea un repositorio vacío en github.com y sube el contenido de esta carpeta (con `git push`, ver abajo; la carpeta oculta `.github` debe subirse).
2. En el repositorio: pestaña **Actions** → «Crear ARK NEXUS.exe (Windows)» → **Run workflow**.
3. Cuando termine (unos 5-10 minutos), abre la ejecución y descarga **ARK-NEXUS-Windows** (Artifacts). Dentro está la carpeta con `ARK NEXUS.exe`.

```
git init -b main
git add .
git commit -m "ARK NEXUS"
git remote add origin https://github.com/TU_USUARIO/ark-nexus.git
git push -u origin main
```
