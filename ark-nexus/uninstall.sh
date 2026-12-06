#!/usr/bin/env bash
# Desinstala ARK NEXUS. Tus datos contables y ajustes NO se borran.
set -u
DESK="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
rm -rf "$HOME/.local/share/ark-nexus"
rm -f "$HOME/.local/bin/ark-nexus" "$HOME/.local/share/applications/ark-nexus.desktop" "$DESK/ark-nexus.desktop"
echo "ARK NEXUS desinstalado."
echo "Tus datos siguen en la carpeta que elegiste (por defecto ~/ARK-NEXUS) y tus ajustes en ~/.config/ark-nexus."
