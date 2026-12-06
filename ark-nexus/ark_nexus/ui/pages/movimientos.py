from datetime import date
import json
from pathlib import Path

from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QLineEdit, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ...core.db import KIND_LABELS
from ...core.fmt import fmt_date, money
from ...core.reports import month_bounds, shift_month
from ..widgets import (FormDialog, button, confirm, export_table, fill_table, info, label, make_table, page_title,
                       selected_id)
from ..import_dialog import ImportDialog

TITLES = {"income": "ingreso", "expense": "gasto", "transfer": "transferencia"}


def signed_money(kind, amount):
    return {"income": "+ ", "expense": "− ", "transfer": "⇄ "}[kind] + money(amount)


def run_transaction_dialog(parent, state, kind, tx=None, duplicate=False):
    """Abre el formulario de ingreso / gasto / transferencia. Devuelve True si guardó."""
    b = state.book
    accounts = [(a["name"], a["id"]) for a in b.list_accounts()]
    if not accounts:
        info(parent, "Sin cuentas", "Primero crea una cuenta en la sección «Cuentas».")
        return False
    fields = [
        dict(key="date", label="Fecha", type="date"),
        dict(key="amount", label="Monto", type="money", positive=True),
        dict(key="account_id", label="Desde la cuenta" if kind == "transfer" else "Cuenta",
             type="choice", choices=accounts),
    ]
    if kind == "transfer":
        fields.append(dict(key="to_account_id", label="Hacia la cuenta", type="choice", choices=accounts))
    else:
        cats = [("Sin categoría", 0)] + [(c["name"], c["id"]) for c in b.list_categories(kind)]
        fields.append(dict(key="category_id", label="Categoría", type="choice", choices=cats))
    fields += [dict(key="description", label="Descripción", type="text"),
               dict(key="tags", label="Etiquetas (opcional)", type="text")]
    values = None
    if tx is not None or duplicate:
        values = dict(tx)
        values["category_id"] = values.get("category_id") or 0
        if duplicate:
            tx = None
    title = ("Editar " if tx is not None else "Duplicar " if duplicate else "Nuevo ") + TITLES[kind]
    vals = FormDialog.ask(parent, title, fields, values, b.decimals, b.symbol)
    if vals is None:
        return False
    if vals.get("category_id") == 0:
        vals["category_id"] = None
    if tx is None:
        same_day = b.list_transactions(vals["date"], vals["date"], kind, vals.get("account_id"))
        description = (vals.get("description") or "").strip().casefold()
        likely_duplicate = any(round(float(r["amount"]), 2) == round(float(vals["amount"]), 2)
                               and (r["description"] or "").strip().casefold() == description
                               for r in same_day)
        if likely_duplicate and not confirm(parent, "Movimiento parecido",
                "Ya existe uno con la misma fecha, cuenta, monto y descripción. ¿Quieres guardarlo de todas formas?",
                "Guardar de todas formas"):
            return False
    try:
        if tx is None:
            b.add_transaction(kind=kind, **vals)
        else:
            b.update_transaction(tx["id"], kind=kind, **vals)
    except ValueError as e:
        info(parent, "No se pudo guardar", str(e))
        return False
    state.changed()
    return True


class MovimientosPage(QWidget):
    def __init__(self, state):
        super().__init__()
        self.state = state
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)
        lay.addWidget(page_title("Movimientos", "swap"))
        lay.addWidget(label("Registra aquí tu dinero que entra, sale o se mueve entre cuentas.", "muted"))
        lay.addWidget(label("Puedes adjuntar comprobantes al perfil (hasta 15 MB por archivo y 100 MB en total). "
                            "El historial local registra altas, cambios y eliminaciones recientes.", "muted", wrap=True))

        top = QHBoxLayout()
        for text, kind, role in (("+ Ingreso", "income", "primary"), ("+ Gasto", "expense", "primary"),
                                 ("⇄ Transferencia", "transfer", None)):
            btn = button(text, role)
            btn.clicked.connect(lambda _=False, k=kind: run_transaction_dialog(self, state, k))
            if kind in ("income", "expense"):
                shortcut = "Ctrl+Shift+I" if kind == "income" else "Ctrl+Shift+G"
                btn.setToolTip(f"{text} ({shortcut})")
                btn.setShortcut(QKeySequence(shortcut))
            top.addWidget(btn)
        top.addStretch()
        b_edit = button("Editar")
        b_edit.clicked.connect(self.edit_selected)
        b_duplicate = button("Duplicar")
        b_duplicate.clicked.connect(self.duplicate_selected)
        b_duplicate.setShortcut(QKeySequence("Ctrl+D"))
        b_duplicate.setToolTip("Crear otro movimiento a partir del seleccionado (Ctrl+D)")
        b_del = button("Eliminar")
        b_del.clicked.connect(self.delete_selected)
        b_csv = button("Exportar CSV")
        b_csv.clicked.connect(lambda: export_table(self, self.table, "movimientos.csv"))
        b_import = button("Importar CSV / Excel", "primary")
        b_import.clicked.connect(self.import_file)
        b_support = button("Adjuntar soporte")
        b_support.clicked.connect(self.attach_support)
        b_support_out = button("Exportar soporte")
        b_support_out.clicked.connect(self.export_support)
        b_audit = button("Historial")
        b_audit.clicked.connect(self.show_audit)
        for w in (b_edit, b_duplicate, b_del, b_import, b_csv):
            top.addWidget(w)
        lay.addLayout(top)
        support_row = QHBoxLayout()
        support_row.addWidget(b_support)
        support_row.addWidget(b_support_out)
        support_row.addWidget(b_audit)
        support_row.addStretch()
        lay.addLayout(support_row)

        fl = QHBoxLayout()
        self.period = QComboBox()
        for lab, key in (("Este mes", "month"), ("Mes anterior", "prev"), ("Últimos 3 meses", "3m"),
                         ("Este año", "year"), ("Todo", "all")):
            self.period.addItem(lab, key)
        self.kind = QComboBox()
        for lab, key in (("Todos los tipos", ""), ("Ingresos", "income"), ("Gastos", "expense"),
                         ("Transferencias", "transfer")):
            self.kind.addItem(lab, key)
        self.account = QComboBox()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar por descripción o etiqueta…")
        self.search_shortcut = QShortcut(QKeySequence(QKeySequence.StandardKey.Find), self)
        self.search_shortcut.activated.connect(self.search.setFocus)
        for w in (self.period, self.kind, self.account):
            w.currentIndexChanged.connect(self.refresh)
            fl.addWidget(w)
        self.search.textChanged.connect(self.refresh)
        fl.addWidget(self.search, 1)
        lay.addLayout(fl)

        self.table = make_table(["Fecha", "Tipo", "Categoría", "Descripción", "Cuenta", "Monto"], stretch_col=3)
        self.table.doubleClicked.connect(self.edit_selected)
        lay.addWidget(self.table, 1)
        self.totals = label("", "muted")
        lay.addWidget(self.totals)

    def _range(self):
        t, key = date.today(), self.period.currentData()
        if key == "month":
            return month_bounds(t.year, t.month)
        if key == "prev":
            return month_bounds(*shift_month(t.year, t.month, -1))
        if key == "3m":
            return month_bounds(*shift_month(t.year, t.month, -2))[0], month_bounds(t.year, t.month)[1]
        if key == "year":
            return f"{t.year}-01-01", f"{t.year}-12-31"
        return None, None

    def refresh(self, *_):
        b = self.state.book
        if not b:
            return
        cur = self.account.currentData()
        self.account.blockSignals(True)
        self.account.clear()
        self.account.addItem("Todas las cuentas", 0)
        for a in b.list_accounts(True):
            self.account.addItem(a["name"], a["id"])
        idx = self.account.findData(cur) if cur else 0
        self.account.setCurrentIndex(max(0, idx))
        self.account.blockSignals(False)

        d1, d2 = self._range()
        rows = b.list_transactions(d1, d2, self.kind.currentData() or None,
                                   self.account.currentData() or None, text=self.search.text().strip(), limit=2000)
        data, ids, inc, exp = [], [], 0.0, 0.0
        for r in rows:
            acc = r["account_name"] + (f" → {r['to_account_name']}" if r["kind"] == "transfer" else "")
            data.append([fmt_date(r["date"]), KIND_LABELS[r["kind"]], r["category_name"] or "—",
                         r["description"] or "", acc, signed_money(r["kind"], r["amount"])])
            ids.append(r["id"])
            if r["kind"] == "income":
                inc += r["amount"]
            elif r["kind"] == "expense":
                exp += r["amount"]
        fill_table(self.table, data, ids, right=(5,))
        self.totals.setText(f"{len(rows)} movimientos  ·  Ingresos {money(inc)}  ·  Gastos {money(exp)}  ·  "
                            f"Balance {money(inc - exp)}")

    def edit_selected(self, *_):
        rid = selected_id(self.table)
        if rid is None:
            info(self, "Editar", "Selecciona primero un movimiento de la lista.")
            return
        tx = self.state.book.get("transactions", rid)
        run_transaction_dialog(self, self.state, tx["kind"], tx)

    def duplicate_selected(self):
        rid = selected_id(self.table)
        if rid is None:
            return info(self, "Duplicar", "Selecciona primero un movimiento de la lista.")
        tx = self.state.book.get("transactions", rid)
        run_transaction_dialog(self, self.state, tx["kind"], tx, duplicate=True)

    def import_file(self):
        ImportDialog(self, self.state).exec()

    def attach_support(self):
        rid = selected_id(self.table)
        if rid is None:
            return info(self, "Adjuntar soporte", "Selecciona primero el movimiento relacionado.")
        path, _ = QFileDialog.getOpenFileName(self, "Elegir soporte del movimiento", str(Path.home()),
                                               "Documentos e imágenes (*.pdf *.png *.jpg *.jpeg *.webp *.xlsx *.csv);;Todos los archivos (*)")
        if not path:
            return
        try:
            self.state.book.add_attachment(rid, path)
        except Exception as e:  # noqa: BLE001
            return info(self, "No se pudo adjuntar", str(e))
        self.state.data_changed.emit()
        notify(self, "Soporte guardado dentro del perfil")

    def export_support(self):
        rid = selected_id(self.table)
        if rid is None:
            return info(self, "Exportar soporte", "Selecciona primero el movimiento relacionado.")
        items = self.state.book.list_attachments(rid)
        if not items:
            return info(self, "Sin soportes", "Este movimiento todavía no tiene archivos adjuntos.")
        choices = [(f"{x['filename']} · {x['added_at']}", x["id"]) for x in items]
        vals = FormDialog.ask(self, "Elegir soporte", [dict(key="attachment", label="Archivo", type="choice", choices=choices)])
        if not vals:
            return
        item = next(x for x in items if x["id"] == vals["attachment"])
        path, _ = QFileDialog.getSaveFileName(self, "Guardar una copia del soporte", str(Path.home() / item["filename"]))
        if not path:
            return
        destination = Path(path)
        if destination.exists():
            if not confirm(self, "Reemplazar archivo", f"Ya existe un archivo en esta ubicación:\n{destination}\n¿Reemplazarlo?",
                           "Reemplazar"):
                return
            destination.unlink()
        try:
            self.state.book.save_attachment(vals["attachment"], destination)
        except Exception as e:  # noqa: BLE001
            return info(self, "No se pudo exportar", str(e))
        info(self, "Soporte exportado", f"Se guardó una copia en:\n{destination}")

    def show_audit(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Historial local de cambios")
        dialog.resize(850, 520)
        layout = QVBoxLayout(dialog)
        layout.addWidget(label("Registro local de las últimas acciones del perfil. Sirve para seguimiento; no es un sello "
                               "de tiempo certificado ni reemplaza la revisión contable.", "muted", wrap=True))
        table = QTableWidget(0, 5)
        table.setHorizontalHeaderLabels(["Fecha", "Sección", "ID", "Acción", "Detalle"])
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.horizontalHeader().setStretchLastSection(True)
        for entry in self.state.book.recent_audit(300):
            row = table.rowCount()
            table.insertRow(row)
            changes = json.dumps(json.loads(entry["changes"]), ensure_ascii=False)
            values = [entry["created_at"], entry["entity"], str(entry["entity_id"]), entry["action"], changes]
            for col, value in enumerate(values):
                table.setItem(row, col, QTableWidgetItem(value))
        layout.addWidget(table, 1)
        close = button("Cerrar")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        dialog.exec()

    def delete_selected(self):
        rid = selected_id(self.table)
        if rid is None:
            info(self, "Eliminar", "Selecciona primero un movimiento de la lista.")
            return
        if confirm(self, "Eliminar movimiento", "¿Seguro que quieres eliminar este movimiento?", "Sí, eliminar"):
            self.state.book.delete("transactions", rid)
            self.state.changed()
