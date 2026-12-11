import sys
import traceback

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from .. import APP_ID, APP_NAME
from ..config import ASSETS_DIR, LOG_FILE, Settings, log_error
from ..core import profiles
from . import theme
from .main_window import MainWindow
from .state import AppState
from .wizard import Wizard


def _excepthook(exc_type, exc, tb):
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    log_error(text)
    sys.__excepthook__(exc_type, exc, tb)
    try:
        QMessageBox.critical(None, APP_NAME, f"Ocurrió un error inesperado:\n\n{exc}\n\n"
                                             f"Los detalles quedaron guardados en:\n{LOG_FILE}")
    except Exception:  # noqa: BLE001
        pass


def main():
    sys.excepthook = _excepthook
    if sys.platform == "win32":      # agrupa la ventana bajo su propio icono en la barra de tareas
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ArkNovum.ArkNexus")
        except Exception:  # noqa: BLE001
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_ID)
    app.setApplicationDisplayName(APP_NAME)
    app.setDesktopFileName(APP_ID)          # en Wayland enlaza la ventana con el icono del escritorio
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(str(ASSETS_DIR / "icon.png")))

    settings = Settings.load()
    theme.apply(app, settings.theme)

    if not settings.first_run_done:
        wiz = Wizard(settings, setup=True)
        if wiz.exec() != QDialog.DialogCode.Accepted or not wiz.result_values:
            return 0
        v = wiz.result_values
        settings.data_dir, settings.theme, settings.first_run_done = v["data_dir"], v["theme"], True
        settings.auto_excel = bool(v.get("auto_excel", True))
        path = profiles.create_profile(v["data_dir"], v["name"], v["symbol"], v["decimals"], v["seed"],
                                       v.get("report_info"))
        settings.active_profile = path.name
        settings.save()
        theme.apply(app, settings.theme)

    # abrir el perfil activo (o el primero que exista; si no hay ninguno, crear «Personal»)
    found = profiles.list_profiles(settings.data_dir)
    path = next((p for _, p in found if p.name == settings.active_profile), found[0][1] if found else None)
    if path is None:
        path = profiles.create_profile(settings.data_dir, "Personal")

    state = AppState(settings)
    state.open_profile(path)
    win = MainWindow(state)
    win.show()
    return app.exec()
