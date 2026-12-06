# ARK NEXUS

Contabilidad personal y de negocio para escritorio (Kubuntu / Ubuntu). Local, privada y con asistente de IA opcional.

## Compilar para Windows con GitHub Actions

Consulta [WINDOWS.md](WINDOWS.md): el flujo incluido en `.github/workflows/build-windows.yml` compila la app portable y publica un ZIP descargable desde **Actions**.

## Instalar (una sola vez)

```bash
unzip ark-nexus.zip && cd ark-nexus
./install.sh
```

El instalador pide tu contraseña solo si faltan `python3-venv` o `libxcb-cursor0`, y necesita internet esta vez
para descargar PySide6 y las demás dependencias. Prepara la versión nueva antes de activarla; si falla la descarga,
conserva la app que ya estaba instalada. Al terminar tendrás el icono **ARK NEXUS** en el escritorio y en el menú de aplicaciones.
Desinstalar: `./uninstall.sh` (no borra tus datos).

## Qué incluye

- **Inicio**: patrimonio, ingresos, gastos, ahorro, gráficas y últimos movimientos.
- **Movimientos**: ingresos, gastos y transferencias; filtros, búsqueda, duplicación rápida y aviso de posibles duplicados. Importa CSV o Excel con vista previa y asignación de columnas antes de guardar.
- **Soportes e historial local**: adjunta comprobantes a los movimientos (hasta 15 MB por archivo y 100 MB por perfil) y consulta las últimas 1.000 acciones registradas.
- **Cuentas y categorías**: varias cuentas por perfil; categorías y presupuestos personalizables.
- **Activos / Pasivos**: lo que tienes y lo que debes. Patrimonio neto = cuentas + activos − pasivos.
- **Mi plan**: presupuesto mensual, regla 50/30/20, metas, sugerencias educativas y un borrador opcional de cuatro semanas creado con IA a partir de agregados de los registros.
- **Reportes**: comparar periodos y resumen anual.
- **Asistente IA** (Ollama, local): chatbot normal que además lee tu contabilidad (cuentas, gastos, deudas, metas) y explica la app. Solo lee, nunca modifica datos.
- **Perfiles**: cada perfil es un archivo SQLite (`*.nexus.db`) en la carpeta que elijas.
- Modo oscuro (negro y dorado) y claro (blanco y dorado), iconos propios, gráficas y cifras animadas, avisos flotantes.

## Asistente de IA

1. Instala Ollama y un modelo, por ejemplo `ollama pull qwen3:4b` (cabe en 4 GB de VRAM).
2. Deja Ollama abierto y pulsa «Probar conexión» en la pantalla del asistente.
3. Cambia el modelo en Ajustes → Asistente de IA local.

En Mi plan puedes pedir un borrador personalizado. Antes de generarlo, la app muestra qué totales compartirá con
la dirección de Ollama configurada; si no es local, esos datos salen del equipo. El borrador no modifica registros
y puede contener errores. La invitación de inicio es opcional, aparece sin bloquear la app, con un retraso variable
entre 25 y 90 segundos, como máximo una vez cada 30 días; se puede desactivar en Ajustes.

## Dónde queda todo

| Qué | Dónde |
|---|---|
| Tus datos | La carpeta que elegiste (por defecto `~/ARK-NEXUS`) |
| Ajustes | `~/.config/ark-nexus/settings.json` |
| Registro de errores | `~/.local/share/ark-nexus/error.log` |

Respaldo: Ajustes → Perfiles → **Respaldar** crea una copia local; **Restaurar copia local** verifica su integridad y la recupera como un perfil nuevo sin sobrescribir los actuales. También puedes activar una copia automática diaria al cerrar cuando hubo cambios; conserva las 10 más recientes por perfil. Estas copias locales no están cifradas.
Los perfiles y los reportes nuevos se guardan con permisos privados para tu cuenta. Si la carpeta de datos permite
acceso a otras cuentas del equipo, Ajustes lo indica y ofrece protegerla. Para guardar un respaldo cifrado, usa
Ajustes → Perfiles → **Respaldar cifrado**; la frase secreta no se guarda y no se puede recuperar si la olvidas.
La restauración del archivo `.nexus.enc` está en la misma sección. El respaldo cifrado incluye los soportes del perfil.
Los respaldos normales y las hojas Excel no están cifrados; el Excel se puede volver a generar después de restaurar el perfil.
El historial de cambios es local y limitado a las últimas 1.000 acciones; sirve para seguimiento, pero no es inmutable,
no identifica a varias personas y no equivale a una auditoría profesional o a un sello de tiempo certificado.

## Reporte en Excel (para tu posición financiera)

Además de la base de datos (`*.nexus.db`), ARK NEXUS guarda un libro de Excel en `<carpeta de datos>/Reportes/<perfil>-<año>.xlsx`.
Se actualiza solo ~8 segundos después de tu último cambio y al cerrar la app (se puede desactivar en Ajustes).
También puedes generarlo a mano: botón **Reporte Excel** (barra superior), **Excel completo** (Reportes) o Ajustes → Reporte en Excel (elige el año).
Al **Respaldar** un perfil, el Excel se guarda junto a la copia de la base de datos.

Hojas: Portada tipo panel con indicadores, gráficos y enlaces internos · Control contable · Posición financiera · Cuentas · Activos · Pasivos ·
Ingresos y gastos · Categorías por mes · Por categoría (presupuesto y 50/30/20) · Mayores movimientos · Movimientos ·
Datos movimientos (tabla estructurada para filtros y tablas dinámicas) · Metas · Evolución patrimonio. Las hojas incluyen
enlaces de navegación; las tablas de datos tienen filtros y filas alternadas.
La hoja **Control contable** organiza campos de identificación, una lista de verificación y espacios de firma para revisión
profesional. El informe se etiqueta como material auxiliar: no es una declaración DIAN, información exógena ni estado
financiero certificado/dictaminado. El contador debe cotejar registros con libros y soportes, completar los datos y
determinar el formato aplicable antes de firmar o presentar documentos.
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
