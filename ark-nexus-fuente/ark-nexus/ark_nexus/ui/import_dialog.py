"""Importación revisable de movimientos desde CSV y Excel."""
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)
from ..core.importer import parse_amount, parse_date, read_rows


class ImportDialog(QDialog):
    def __init__(self, parent, state):
        super().__init__(parent)
        self.setWindowTitle("Importar movimientos")
        self.setMinimumSize(760, 560)
        self.state = state
        self.rows, self.headers = [], []
        root = QVBoxLayout(self)
        top = QHBoxLayout()
        self.path_label = QLabel("Elige un archivo CSV o Excel para comenzar.")
        top.addWidget(self.path_label, 1)
        browse = QPushButton("Elegir archivo…")
        browse.clicked.connect(self.choose_file)
        top.addWidget(browse)
        root.addLayout(top)

        self.has_header = QCheckBox("La primera fila contiene encabezados")
        self.has_header.setChecked(True)
        self.has_header.toggled.connect(self.rebuild_columns)
        root.addWidget(self.has_header)
        form = QFormLayout()
        self.mapping = {}
        for key, title in (("date", "Fecha"), ("amount", "Monto"), ("description", "Descripción")):
            combo = QComboBox()
            self.mapping[key] = combo
            form.addRow(title, combo)
        self.kind = QComboBox()
        self.kind.addItem("Gasto", "expense")
        self.kind.addItem("Ingreso", "income")
        form.addRow("Tipo (para todas las filas)", self.kind)
        self.account = QComboBox()
        for a in state.book.list_accounts():
            self.account.addItem(a["name"], a["id"])
        form.addRow("Cuenta", self.account)
        self.category = QComboBox()
        self.kind.currentIndexChanged.connect(self._categories)
        self._categories()
        form.addRow("Categoría", self.category)
        root.addLayout(form)
        root.addWidget(QLabel("El tipo y la categoría elegidos se aplican a todas las filas; los montos se importan como valores positivos."))
        root.addWidget(QLabel("Vista previa de los datos interpretados (hasta 12 filas):"))
        self.preview = QTableWidget(0, 3)
        self.preview.setHorizontalHeaderLabels(["Fecha", "Monto", "Descripción"])
        self.preview.horizontalHeader().setStretchLastSection(True)
        self.preview.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        root.addWidget(self.preview, 1)
        self.summary = QLabel("La importación no modifica nada hasta que pulses Importar.")
        self.summary.setWordWrap(True)
        root.addWidget(self.summary)
        buttons = QDialogButtonBox()
        self.import_button = buttons.addButton("Importar movimientos", QDialogButtonBox.ButtonRole.AcceptRole)
        self.import_button.setEnabled(False)
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        self.import_button.clicked.connect(self.import_rows)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        for combo in self.mapping.values():
            combo.currentIndexChanged.connect(self.refresh_preview)
        self.kind.currentIndexChanged.connect(self.refresh_preview)

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Seleccionar extracto", str(Path.home()),
                                               "CSV / Excel (*.csv *.xlsx *.xlsm)")
        if not path:
            return
        try:
            rows = read_rows(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "No se pudo leer el archivo", str(e))
            return
        if not rows:
            QMessageBox.information(self, "Archivo vacío", "El archivo no contiene filas para importar.")
            return
        self.path_label.setText(Path(path).name)
        self.rows = rows
        self.rebuild_columns()

    def rebuild_columns(self, *_):
        if not self.rows:
            return
        count = max(map(len, self.rows))
        first = self.rows[0] if self.has_header.isChecked() else []
        self.headers = [str(first[i]).strip() if i < len(first) and str(first[i]).strip() else f"Columna {i + 1}"
                        for i in range(count)]
        aliases = {"date": ("fecha", "date", "posted", "trans date"),
                   "amount": ("monto", "valor", "amount", "importe", "debito", "crédito", "credito"),
                   "description": ("descripcion", "descripción", "detalle", "description", "concepto")}
        for key, combo in self.mapping.items():
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(self.headers)
            index = next((i for i, h in enumerate(self.headers) if any(a in h.lower() for a in aliases[key])),
                         min(0, count - 1))
            if key == "amount" and index == 0 and count > 1:
                index = 1
            combo.setCurrentIndex(index)
            combo.blockSignals(False)
        self.refresh_preview()
        self.import_button.setEnabled(bool(self._data_rows()) and self.account.count() > 0)
        if not self.account.count():
            self.summary.setText("Primero crea una cuenta en la sección Cuentas para poder importar movimientos.")

    def _data_rows(self):
        return self.rows[1:] if self.has_header.isChecked() else self.rows

    def _categories(self, *_):
        current = self.category.currentData()
        kind = self.kind.currentData()
        self.category.blockSignals(True)
        self.category.clear()
        self.category.addItem("Sin categoría", None)
        for c in self.state.book.list_categories(kind):
            self.category.addItem(c["name"], c["id"])
        idx = self.category.findData(current)
        self.category.setCurrentIndex(max(0, idx))
        self.category.blockSignals(False)

    def _mapped(self, row):
        vals = {}
        for key, combo in self.mapping.items():
            col = combo.currentIndex()
            vals[key] = row[col] if 0 <= col < len(row) else ""
        return vals

    def refresh_preview(self, *_):
        data = self._data_rows()
        self.preview.setRowCount(min(12, len(data)))
        valid = 0
        for i, row in enumerate(data[:12]):
            vals = self._mapped(row)
            parsed_date = parse_date(vals["date"])
            try:
                amount = parse_amount(vals["amount"])
                valid += int(bool(parsed_date))
                amount_text = f"{amount:,.2f}"
            except (TypeError, ValueError):
                amount_text = "Revisar"
            values = [parsed_date or "Fecha inválida", amount_text, str(vals["description"] or "")]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col == 0 and not parsed_date or col == 1 and amount_text == "Revisar":
                    item.setForeground(QColor("#d94b4b"))
                self.preview.setItem(i, col, item)
        self.summary.setText(f"{len(data)} filas disponibles. {valid} de las primeras {min(12, len(data))} parecen válidas. "
                             "Revisa fecha, monto y columnas antes de importar.")

    def import_rows(self):
        b = self.state.book
        account_id, category_id, kind = self.account.currentData(), self.category.currentData(), self.kind.currentData()
        existing = {(t["date"], t["kind"], round(float(t["amount"]), 2), t["account_id"],
                     (t["description"] or "").strip().casefold())
                    for t in b.all("transactions")}
        added = skipped = 0
        errors = []
        for line_no, row in enumerate(self._data_rows(), start=2 if self.has_header.isChecked() else 1):
            try:
                vals = self._mapped(row)
                tx_date = parse_date(vals["date"])
                if not tx_date:
                    raise ValueError("fecha inválida")
                amount = parse_amount(vals["amount"])
                description = str(vals["description"] or "").strip()[:300]
                key = (tx_date, kind, round(amount, 2), account_id, description.casefold())
                if key in existing:
                    skipped += 1
                    continue
                b.add_transaction(date=tx_date, kind=kind, amount=amount, account_id=account_id,
                                  category_id=category_id, description=description, tags="")
                existing.add(key)
                added += 1
            except Exception as e:  # noqa: BLE001
                if len(errors) < 5:
                    errors.append(f"Fila {line_no}: {e}")
        if added:
            self.state.changed()
        message = f"Se importaron {added} movimientos. Se omitieron {skipped} posibles duplicados."
        if errors:
            message += "\n\nFilas omitidas:\n" + "\n".join(errors)
        QMessageBox.information(self, "Importación terminada", message)
        self.accept()
