"""Autoprueba de la interfaz (sin intervención): abre la ventana, recorre las pantallas, el asistente de inicio,
los temas y genera el reporte Excel. Se usa en la compilación automática: `run.py --selftest <archivo-resultado>`."""
import tempfile
import traceback
from pathlib import Path


def _run_checks(log):
    from PySide6.QtWidgets import QApplication

    from .config import Settings
    from .core import excel_report, profiles
    from .ui import icons, theme
    from .ui.main_window import MainWindow
    from .ui.state import AppState
    from .ui.wizard import Wizard

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    tmp = Path(tempfile.mkdtemp(prefix="ark-selftest-"))
    settings = Settings()
    settings.data_dir = str(tmp)
    theme.apply(app, "dark")
    log("tema aplicado")

    for name in ("home", "swap", "wallet", "chart", "sparkles", "sliders", "table"):
        assert not icons.pixmap(name, "#D4AF37", 20, 2.0).isNull(), f"icono vacío: {name}"
    log("iconos SVG ok")

    path = profiles.create_profile(str(tmp), "Prueba", "$", 0, True)
    state = AppState(settings)
    state.open_profile(path)
    win = MainWindow(state)
    win.show()
    app.processEvents()
    for i in range(win.stack.count()):
        win.stack.setCurrentIndex(i)
        app.processEvents()
    log(f"{win.stack.count()} pantallas recorridas")

    win._hover_open = True                      # barra lateral abierta / cerrada
    win._sync_sidebar(animate=False)
    win._hover_open = False
    win._sync_sidebar(animate=False)
    state.set_theme("light")
    app.processEvents()
    state.set_theme("dark")
    app.processEvents()
    log("barra lateral y temas ok")

    for setup in (True, False):
        wiz = Wizard(settings, setup=setup)
        wiz.show()
        for i in range(wiz.stack.count()):
            wiz.stack.setCurrentIndex(i)
            wiz._update(animated=False)
            app.processEvents()
        wiz.close()
    log("asistente de inicio y tutorial ok")

    out = excel_report.export_excel(state.book, tmp / "Reportes")
    assert out.exists() and out.stat().st_size > 5000, "reporte Excel vacío"
    log(f"reporte Excel ok ({out.stat().st_size} bytes)")
    win.close()


def run(out_path=None):
    lines, code = [], 0

    def log(msg):
        lines.append(msg)

    try:
        _run_checks(log)
        lines.append("AUTOPRUEBA OK")
    except Exception:  # noqa: BLE001
        lines.append("AUTOPRUEBA FALLÓ\n" + traceback.format_exc())
        code = 1
    text = "\n".join(lines)
    if out_path:
        Path(out_path).write_text(text, encoding="utf-8")
    else:
        print(text)
    return code
