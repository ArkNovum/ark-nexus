"""Cargador de extensiones. Mira plugins/_ejemplo.py para ver cómo crear una."""
import importlib.util
import traceback

from ..config import APP_DIR, USER_PLUGINS_DIR, log_error


def load_plugins(state):
    """Devuelve [(nombre, glifo, widget)] de cada extensión válida."""
    found = []
    for folder in (APP_DIR / "plugins", USER_PLUGINS_DIR):
        if not folder.is_dir():
            continue
        for f in sorted(folder.glob("*.py")):
            if f.name.startswith("_"):
                continue
            try:
                spec = importlib.util.spec_from_file_location(f"ark_plugin_{f.stem}", f)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                meta = mod.PLUGIN
                found.append((meta["name"], meta.get("glyph", "✚"), meta["create"](state)))
            except Exception:  # noqa: BLE001  una extensión rota no debe tumbar la app
                log_error(f"Extensión {f.name} falló:\n{traceback.format_exc()}")
    return found
