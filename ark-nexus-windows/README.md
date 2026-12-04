# ARK NEXUS

Contabilidad personal y de negocio para escritorio (Kubuntu / Ubuntu). Local, privada y con asistente de IA opcional.

## Instalar (una sola vez)

```bash
unzip ark-nexus.zip && cd ark-nexus
./install.sh
```

El instalador pide tu contraseña solo si faltan `python3-venv` o `libxcb-cursor0`, y necesita internet esta vez
para descargar PySide6. Al terminar tendrás el icono **ARK NEXUS** en el escritorio y en el menú de aplicaciones.
Desinstalar: `./uninstall.sh` (no borra tus datos).

## Qué incluye

- **Inicio**: patrimonio, ingresos, gastos, ahorro, gráficas y últimos movimientos.
- **Movimientos**: ingresos, gastos y transferencias; filtros, búsqueda y exportación CSV.
- **Cuentas y categorías**: varias cuentas por perfil; categorías y presupuestos personalizables.
- **Activos / Pasivos**: lo que tienes y lo que debes. Patrimonio neto = cuentas + activos − pasivos.
- **Mi plan**: presupuesto mensual, regla 50/30/20, metas de ahorro y colchón de emergencia.
- **Reportes**: comparar periodos y resumen anual.
- **Asistente IA** (Ollama, local): chatbot normal que además lee tu contabilidad (cuentas, gastos, deudas, metas) y explica la app. Solo lee, nunca modifica datos.
- **Perfiles**: cada perfil es un archivo SQLite (`*.nexus.db`) en la carpeta que elijas.
- Modo oscuro (negro y dorado) y claro (blanco y dorado), iconos propios, gráficas y cifras animadas, avisos flotantes.

## Asistente de IA

1. Instala Ollama y un modelo, por ejemplo `ollama pull qwen3:4b` (cabe en 4 GB de VRAM).
2. Deja Ollama abierto y pulsa «Probar conexión» en la pantalla del asistente.
3. Cambia el modelo en Ajustes → Asistente de IA local.

## Dónde queda todo

| Qué | Dónde |
|---|---|
| Tus datos | La carpeta que elegiste (por defecto `~/ARK-NEXUS`) |
| Ajustes | `~/.config/ark-nexus/settings.json` |
| Registro de errores | `~/.local/share/ark-nexus/error.log` |

Respaldo: Ajustes → Perfiles → Respaldar. También puedes copiar los archivos `*.nexus.db`.

## Reporte en Excel (para tu posición financiera)

Además de la base de datos (`*.nexus.db`), ARK NEXUS guarda un libro de Excel en `<carpeta de datos>/Reportes/<perfil>-<año>.xlsx`.
Se actualiza solo ~8 segundos después de tu último cambio y al cerrar la app (se puede desactivar en Ajustes).
También puedes generarlo a mano: botón **Reporte Excel** (barra superior), **Excel completo** (Reportes) o Ajustes → Reporte en Excel (elige el año).
Al **Respaldar** un perfil, el Excel se guarda junto a la copia de la base de datos.

Hojas: Portada · Posición financiera (con indicadores) · Cuentas · Activos · Pasivos · Ingresos y gastos (mes a mes, comparado con el año anterior, con gráfica) ·
Categorías por mes · Por categoría (con presupuesto y 50/30/20) · Mayores movimientos · Movimientos (con filtros y totales de las filas visibles) · Metas · Evolución patrimonio.
Los totales son fórmulas de Excel. La fecha de corte es el 31 de diciembre del año elegido (o hoy si el año no ha terminado).
Activos y pasivos usan el valor registrado en la app. Revisa las cifras con tu contador antes de declarar.

## «POWERED BY ARK NOVUM»

Solo aparece en Ajustes → Acerca de (a la derecha): «POWERED BY ARK NOVUM» y el logo. La barra lateral no lleva marca de ARK NOVUM y queda contraída (solo iconos) y se abre sola, flotando sobre el contenido, al acercar el mouse (`assets/ark_novum_logo.png`).
En ventanas bajas (menos de 760 px) se oculta el logo y queda solo el texto. Para cambiar el logo, reemplaza ese PNG
(o cambia la ruta en `ark_nexus/ui/branding.py`) y ejecuta `./install.sh` otra vez.

## Extender la app

- **Extensiones**: copia `plugins/_ejemplo.py` con otro nombre (sin guion bajo) a `~/.config/ark-nexus/plugins/`.
  Aparece como un botón nuevo en la barra lateral.
- **Base de datos**: el esquema está en `ark_nexus/core/db.py` y se versiona con `PRAGMA user_version`
  (hay un punto marcado para añadir migraciones).
- **Estructura**: `core/` (datos, reportes, IA; sin Qt) y `ui/` (pantallas). Pruebas: `python -m unittest discover -s tests`.

## Si algo falla

Abre `~/.local/share/ark-nexus/error.log` y copia lo último que aparezca. Para ver errores en vivo:
`~/.local/bin/ark-nexus` desde una terminal.
