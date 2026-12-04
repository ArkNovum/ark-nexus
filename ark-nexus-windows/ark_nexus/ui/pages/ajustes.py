from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLineEdit, QScrollArea, QSpinBox,
                               QVBoxLayout, QWidget)

from ... import APP_NAME, VERSION
from datetime import date

from ...core import ai, excel_report, profiles
from ...core.fmt import set_money_format
from ..branding import PoweredBy
from ..widgets import FormDialog, button, card, confirm, info, label, notify, page_title


def _row(*widgets):
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    for w in widgets:
        lay.addWidget(w)
    lay.addStretch()
    return box


class AjustesPage(QWidget):
    def __init__(self, state, on_tutorial):
        super().__init__()
        self.state = state
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(14)
        lay.addWidget(page_title("Ajustes", "sliders"))

        # --- perfiles
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        self.profile_lbl = label("", "muted", wrap=True)
        v.addWidget(self.profile_lbl)
        btns = []
        for text, fn in (("+ Nuevo perfil", self.new_profile), ("Renombrar", self.rename), ("Respaldar…", self.backup),
                         ("Eliminar perfil", self.delete)):
            b = button(text)
            b.clicked.connect(fn)
            btns.append(b)
        v.addWidget(_row(*btns))
        lay.addWidget(card("Perfiles", box))

        # --- datos
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        self.folder_lbl = label("", "muted", wrap=True)
        v.addWidget(self.folder_lbl)
        b1, b2 = button("Cambiar carpeta…"), button("Abrir carpeta")
        b1.clicked.connect(self.change_folder)
        b2.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.state.settings.data_dir)))
        v.addWidget(_row(b1, b2))
        lay.addWidget(card("Dónde se guardan tus datos", box))

        # --- reporte en Excel
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(label("Además de la base de datos (*.nexus.db), ARK NEXUS guarda un libro de Excel con una hoja por "
                          "sección: posición financiera, cuentas, activos, pasivos, ingresos y gastos, categorías, "
                          "movimientos, metas y evolución del patrimonio. Sirve para revisar tus cifras o preparar tu "
                          "declaración.", "muted", wrap=True))
        self.auto_excel = QCheckBox("Actualizar el reporte solo, mientras uso la app y al cerrarla")
        self.auto_excel.toggled.connect(self.save_auto_excel)
        v.addWidget(self.auto_excel)
        self.xl_year = QSpinBox()
        self.xl_year.setRange(2000, 2100)
        self.xl_year.setValue(date.today().year)
        b_now = button("Generar ahora", "primary", icon="table")
        b_open = button("Abrir carpeta de reportes", icon="folder")
        b_now.clicked.connect(self.excel_now)
        b_open.clicked.connect(self.open_reports)
        v.addWidget(_row(label("Año:"), self.xl_year, b_now, b_open))
        lay.addWidget(card("Reporte en Excel", box))

        # --- moneda
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        self.symbol = QLineEdit()
        self.symbol.setMaximumWidth(90)
        self.decimals = QComboBox()
        self.decimals.addItem("Sin decimales", 0)
        self.decimals.addItem("2 decimales", 2)
        save = button("Guardar moneda")
        save.clicked.connect(self.save_currency)
        v.addWidget(_row(label("Símbolo:"), self.symbol, label("Decimales:"), self.decimals, save))
        lay.addWidget(card("Moneda de este perfil", box))

        # --- apariencia
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Oscuro (negro y dorado)", "dark")
        self.theme_combo.addItem("Claro (blanco y dorado)", "light")
        self.theme_combo.activated.connect(lambda _: state.set_theme(self.theme_combo.currentData()))
        lay.addWidget(card("Apariencia", _row(self.theme_combo)))

        # --- IA
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(label("El asistente usa Ollama en tu computador. Con 4 GB de VRAM funcionan bien modelos de "
                          "unos 3 a 4 mil millones de parámetros (por ejemplo qwen3:4b o qwen2.5:3b).", "muted", wrap=True))
        self.host = QLineEdit()
        self.model = QComboBox()
        self.model.setEditable(True)
        find, save_ai = button("Buscar modelos"), button("Guardar IA", "primary")
        find.clicked.connect(self.find_models)
        save_ai.clicked.connect(self.save_ai)
        v.addWidget(_row(label("Dirección:"), self.host))
        v.addWidget(_row(label("Modelo:"), self.model, find, save_ai))
        lay.addWidget(card("Asistente de IA local", box))

        # --- ayuda
        tut = button("Ver tutorial de nuevo")
        tut.clicked.connect(on_tutorial)
        lay.addWidget(card("Ayuda", _row(tut)))
        about = QWidget()
        v = QVBoxLayout(about)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(label(f"{APP_NAME} · versión {VERSION}", "muted"))
        v.addWidget(PoweredBy(image_width=110, show_line=False), 0, Qt.AlignmentFlag.AlignRight)
        lay.addWidget(card("Acerca de", about))
        lay.addStretch()

    def refresh(self):
        b, s = self.state.book, self.state.settings
        if not b:
            return
        self.profile_lbl.setText(f"Perfil activo: {b.name}\nArchivo: {b.path}")
        self.folder_lbl.setText(s.data_dir)
        self.auto_excel.blockSignals(True)
        self.auto_excel.setChecked(bool(s.auto_excel))
        self.auto_excel.blockSignals(False)
        self.symbol.setText(b.symbol)
        self.decimals.setCurrentIndex(max(0, self.decimals.findData(b.decimals)))
        self.theme_combo.setCurrentIndex(max(0, self.theme_combo.findData(s.theme)))
        if not self.host.hasFocus():
            self.host.setText(s.ai_host)
        if self.model.count() == 0 or self.model.currentText() != s.ai_model:
            self.model.setEditText(s.ai_model)

    # ---------- perfiles ----------
    def new_profile(self):
        vals = FormDialog.ask(self, "Nuevo perfil", [
            dict(key="name", label="Nombre del perfil", type="text", required=True),
            dict(key="symbol", label="Símbolo de moneda", type="text", default="$"),
            dict(key="decimals", label="Decimales", type="choice", choices=[("Sin decimales", 0), ("2 decimales", 2)]),
            dict(key="seed", label="Crear cuentas y categorías sugeridas", type="choice",
                 choices=[("Sí", 1), ("No, empezar vacío", 0)])])
        if vals:
            path = profiles.create_profile(self.state.settings.data_dir, vals["name"], vals["symbol"] or "$",
                                           vals["decimals"], bool(vals["seed"]))
            self.state.open_profile(path)

    def rename(self):
        vals = FormDialog.ask(self, "Renombrar perfil", [dict(key="name", label="Nuevo nombre", type="text", required=True)],
                              {"name": self.state.book.name})
        if vals:
            self.state.book.set_meta("name", vals["name"])
            self.state.profile_changed.emit()
            self.state.data_changed.emit()

    def backup(self):
        dest = QFileDialog.getExistingDirectory(self, "¿Dónde guardar el respaldo?", str(Path.home()))
        if dest:
            out = profiles.backup_profile(self.state.book.path, dest)
            msg = f"Copia de la base de datos guardada en:\n{out}"
            try:                                   # junto al respaldo va también el reporte en Excel
                msg += f"\n\nReporte en Excel:\n{excel_report.export_excel(self.state.book, dest)}"
            except Exception:  # noqa: BLE001
                pass
            info(self, "Respaldo listo", msg)

    def delete(self):
        b = self.state.book
        if not confirm(self, "Eliminar perfil", f"Se borrará el perfil «{b.name}» y todos sus datos. "
                       "Esto no se puede deshacer (haz un respaldo antes si dudas). ¿Continuar?", "Sí, borrar todo"):
            return
        path = b.path
        data_dir = self.state.settings.data_dir
        b.close()
        self.state.book = None
        profiles.delete_profile(path)
        rest = profiles.list_profiles(data_dir)
        self.state.open_profile(rest[0][1] if rest else profiles.create_profile(data_dir, "Personal"))

    # ---------- datos ----------
    def change_folder(self):
        s = self.state.settings
        new = QFileDialog.getExistingDirectory(self, "Elige la carpeta de datos", s.data_dir)
        if not new or Path(new) == Path(s.data_dir):
            return
        active = self.state.book.path.name
        if profiles.list_profiles(s.data_dir) and confirm(
                self, "Carpeta nueva", "¿Copiar tus perfiles actuales a la carpeta nueva?\n"
                "(Los originales se conservan en la carpeta anterior.)", "Sí, copiar"):
            profiles.copy_profiles(s.data_dir, new)
        s.data_dir = new
        s.save()
        found = profiles.list_profiles(new)
        target = next((p for _, p in found if p.name == active), found[0][1] if found else None)
        self.state.open_profile(target or profiles.create_profile(new, "Personal"))

    # ---------- reporte Excel ----------
    def _reports_dir(self):
        return Path(self.state.settings.data_dir) / "Reportes"

    def save_auto_excel(self, on):
        s = self.state.settings
        s.auto_excel = bool(on)
        s.save()
        notify(self, "Reporte automático " + ("activado" if on else "desactivado"))

    def excel_now(self):
        try:
            out = excel_report.export_excel(self.state.book, self._reports_dir(), self.xl_year.value())
        except Exception as e:  # noqa: BLE001
            return info(self, "No se pudo crear el reporte", str(e))
        notify(self, f"Reporte guardado en {out}")

    def open_reports(self):
        d = self._reports_dir()
        d.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    # ---------- moneda / IA ----------
    def save_currency(self):
        b = self.state.book
        b.set_meta("currency_symbol", self.symbol.text().strip() or "$")
        b.set_meta("decimals", self.decimals.currentData())
        set_money_format(b.symbol, b.decimals)
        self.state.changed()
        notify(self, "Moneda guardada")

    def find_models(self):
        try:
            models = ai.list_models(self.host.text().strip())
        except ai.AIError as e:
            return info(self, "Sin conexión", str(e))
        cur = self.model.currentText()
        self.model.clear()
        self.model.addItems(models)
        self.model.setEditText(cur)
        info(self, "Modelos", f"Encontré {len(models)} modelo(s). Elige uno en la lista y pulsa «Guardar IA».")

    def save_ai(self):
        s = self.state.settings
        s.ai_host = self.host.text().strip() or "http://127.0.0.1:11434"
        s.ai_model = self.model.currentText().strip() or "qwen3:4b"
        s.save()
        notify(self, "Ajustes de IA guardados")
