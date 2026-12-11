"""Ajustes globales de la app (guardados en ~/.config/ark-nexus/settings.json)."""
import json
import os
import stat
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = APP_DIR / "assets"
IS_WINDOWS = os.name == "nt"
if IS_WINDOWS:      # carpetas estándar de Windows (en Linux se mantiene ~/.config y ~/.local/share)
    CONFIG_DIR = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "ARK NEXUS"
else:
    CONFIG_DIR = Path.home() / ".config" / "ark-nexus"
CONFIG_FILE = CONFIG_DIR / "settings.json"
USER_PLUGINS_DIR = CONFIG_DIR / "plugins"
if IS_WINDOWS:
    STATE_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "ARK NEXUS"
else:
    STATE_DIR = Path.home() / ".local" / "share" / "ark-nexus"
LOG_FILE = STATE_DIR / "error.log"

DEFAULTS = {
    "data_dir": str(Path.home() / "ARK-NEXUS"),
    "active_profile": "",
    "theme": "dark",            # dark | light
    "first_run_done": False,
    "auto_excel": True,         # guardar también un reporte .xlsx en <carpeta de datos>/Reportes
    "auto_backup": False,       # copia diaria del perfil local al cerrar, solo cuando hubo cambios
    "ai_host": "http://127.0.0.1:11434",
    "ai_model": "qwen3:4b",
    "offer_personal_plan": True,
    "plan_offer_last_shown": "",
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
        private_mkdir(CONFIG_DIR)
        tmp = CONFIG_FILE.with_suffix(".json.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._d, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, CONFIG_FILE)
            os.chmod(CONFIG_FILE, 0o600)
        finally:
            tmp.unlink(missing_ok=True)


def log_error(text):
    """Guarda errores en ~/.local/share/ark-nexus/error.log (útil si la app se abre desde el icono)."""
    import datetime
    try:
        private_mkdir(STATE_DIR)
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(LOG_FILE, flags, 0o600)
        os.chmod(LOG_FILE, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}]\n{text}\n")
    except OSError:
        pass


def private_mkdir(path):
    """Crea y endurece directorios internos de configuración y registro."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass
    return path


def private_file(path):
    """Restringe un archivo de la app al usuario actual."""
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def directory_permissions(path):
    """Devuelve si una carpeta existente impide acceso a grupo y otros, y su modo."""
    if IS_WINDOWS:   # Windows no usa modos POSIX: el acceso lo controlan los permisos NTFS de la cuenta
        return Path(path).exists(), None
    try:
        info = Path(path).stat()
        mode = stat.S_IMODE(info.st_mode)
    except OSError:
        return False, None
    owned = not hasattr(os, "getuid") or info.st_uid == os.getuid()
    return owned and not bool(mode & 0o077), mode
