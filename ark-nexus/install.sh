#!/usr/bin/env bash
# Instalador de ARK NEXUS para Kubuntu / Ubuntu (no necesita root salvo para 2 paquetes del sistema).
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.local/share/ark-nexus"
BIN="$HOME/.local/bin"
APPS="$HOME/.local/share/applications"
APP_STAGE="$DEST/app.stage.$$"
APP_PREVIOUS="$DEST/app.previous.$$"

cleanup() {
  rm -rf "$APP_STAGE"
}
trap cleanup EXIT

echo "== Instalando ARK NEXUS =="

# 1) Paquetes del sistema que suelen faltar
need=()
python3 -c "import venv, ensurepip" 2>/dev/null || need+=(python3-venv)
dpkg -s libxcb-cursor0 >/dev/null 2>&1 || need+=(libxcb-cursor0)
if [ ${#need[@]} -gt 0 ]; then
  echo "Necesito instalar: ${need[*]} (te pedirá tu contraseña)"
  sudo apt-get update -qq
  sudo apt-get install -y "${need[@]}"
fi

# 2) Preparar una versión nueva aparte (tus datos, ajustes y app actual NO se tocan)
mkdir -p "$DEST" "$BIN" "$APPS" "$APP_STAGE"
cp -r "$SRC/run.py" "$SRC/ark_nexus" "$SRC/assets" "$SRC/plugins" "$SRC/requirements.txt" "$APP_STAGE/"

# 3) Entorno de Python propio (necesita internet para descargar dependencias)
if [ ! -x "$DEST/venv/bin/python" ]; then
  python3 -m venv "$DEST/venv"
fi
"$DEST/venv/bin/pip" install -r "$APP_STAGE/requirements.txt"

# 4) Activar la nueva versión solo cuando sus dependencias quedaron instaladas.
if [ -d "$DEST/app" ]; then
  mv "$DEST/app" "$APP_PREVIOUS"
fi
if ! mv "$APP_STAGE" "$DEST/app"; then
  if [ -d "$APP_PREVIOUS" ]; then mv "$APP_PREVIOUS" "$DEST/app"; fi
  echo "No pude activar la actualización; se conservó la versión anterior." >&2
  exit 1
fi
rm -rf "$APP_PREVIOUS"

# 5) Comando y accesos directos
cat > "$BIN/ark-nexus" <<LAUNCH
#!/usr/bin/env bash
exec "$DEST/venv/bin/python" "$DEST/app/run.py" "\$@"
LAUNCH
chmod +x "$BIN/ark-nexus"

DESKTOP_FILE="$(mktemp)"
cat > "$DESKTOP_FILE" <<ENTRY
[Desktop Entry]
Type=Application
Version=1.0
Name=ARK NEXUS
GenericName=Contabilidad
Comment=Contabilidad personal y de negocio, local y privada
Exec=$BIN/ark-nexus
Icon=$DEST/app/assets/icon.png
Terminal=false
Categories=Office;Finance;
StartupWMClass=ark-nexus
StartupNotify=true
ENTRY

install -m 755 "$DESKTOP_FILE" "$APPS/ark-nexus.desktop"
DESK="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
mkdir -p "$DESK"
install -m 755 "$DESKTOP_FILE" "$DESK/ark-nexus.desktop"
gio set "$DESK/ark-nexus.desktop" metadata::trusted true 2>/dev/null || true
rm -f "$DESKTOP_FILE"
update-desktop-database "$APPS" 2>/dev/null || true
trap - EXIT

echo
echo "Listo. Ya tienes el icono «ARK NEXUS» en tu escritorio y en el menú de aplicaciones."
echo "Si no lo ves de inmediato, espera unos segundos o cierra y abre el escritorio."
