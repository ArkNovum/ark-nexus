"""Ajustes globales de la app.

Linux:   ajustes en ~/.config/ark-nexus/settings.json · registro de errores en ~/.local/share/ark-nexus/error.log
Windows: ajustes en %APPDATA%\\ARK-NEXUS\\settings.json · registro de errores en %LOCALAPPDATA%\\ARK-NEXUS\\error.log
"""
import json
import os
import sys
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"

APP_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = APP_DIR / "assets"
if IS_WINDOWS:
    CONFIG_DIR = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "ARK-NEXUS"
    STATE_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "ARK-NEXUS"
    _docs = Path.home() / "Documents"
    DEFAULT_DATA_DIR = (_docs if _docs.is_dir() else Path.home()) / "ARK-NEXUS"
else:
    CONFIG_DIR = Path.home() / ".config" / "ark-nexus"
    STATE_DIR = Path.home() / ".local" / "share" / "ark-nexus"
    DEFAULT_DATA_DIR = Path.home() / "ARK-NEXUS"
CONFIG_FILE = CONFIG_DIR / "settings.json"
USER_PLUGINS_DIR = CONFIG_DIR / "plugins"
LOG_FILE = STATE_DIR / "error.log"

DEFAULTS = {
    "data_dir": str(DEFAULT_DATA_DIR),
    "active_profile": "",
    "theme": "dark",            # dark | light
    "first_run_done": False,
    "auto_excel": True,         # guardar también un reporte .xlsx en <carpeta de datos>/Reportes
    "ai_host": "http://127.0.0.1:11434",
    "ai_model": "qwen3:4b",
}


class Settings:
    def __init__(self, data=None):
        self.__dict__["_d"] = dict(DEFAULTS)
        if data:
            self._d.update({k: v for k, v in data.items() if k in DEFAULTS})

    def __getattr__(self, key):
        try:
            return self._d[key]
        except KeyError:
            raise AttributeError(key)

    def __setattr__(self, key, value):
        if key not in DEFAULTS:
            raise AttributeError(key)
        self._d[key] = value

    @classmethod
    def load(cls):
        try:
            return cls(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return cls()

    def save(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(self._d, indent=2, ensure_ascii=False), encoding="utf-8")


def log_error(text):
    """Guarda errores en LOG_FILE (útil si la app se abre desde el icono y no hay terminal)."""
    import datetime
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}]\n{text}\n")
    except OSError:
        pass
