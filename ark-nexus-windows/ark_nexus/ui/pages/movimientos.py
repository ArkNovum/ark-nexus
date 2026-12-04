from datetime import date

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from ...core.db import KIND_LABELS
from ...core.fmt import fmt_date, money
from ...core.reports import month_bounds, shift_month
from ..widgets import (FormDialog, button, confirm, export_table, fill_table, info, label, make_table, page_title,
                       selected_id)

TITLES = {"income": "ingreso", "expense": "gasto", "transfer": "transferencia"}


def signed_money(kind, amount):
    return {"income": "+ ", "expense": "− ", "transfer": "⇄ "}[kind] + money(amount)


def run_transaction_dialog(parent, state, kind, tx=None):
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
    if tx is not None:
        values = dict(tx)
        values["category_id"] = values.get("category_id") or 0
    title = ("Editar " if tx is not None else "Nuevo ") + TITLES[kind]
    vals = FormDialog.ask(parent, title, fields, values, b.decimals, b.symbol)
    if vals is None:
        return False
    if vals.get("category_id") == 0:
        vals["category_id"] = None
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

        top = QHBoxLayout()
        for text, kind, role in (("+ Ingreso", "income", "primary"), ("+ Gasto", "expense", "primary"),
                                 ("⇄ Transferencia", "transfer", None)):
            btn = button(text, role)
            btn.clicked.connect(lambda _=False, k=kind: run_transaction_dialog(self, state, k))
            top.addWidget(btn)
        top.addStretch()
        b_edit = button("Editar")
        b_edit.clicked.connect(self.edit_selected)
        b_del = button("Eliminar")
        b_del.clicked.connect(self.delete_selected)
        b_csv = button("Exportar CSV")
        b_csv.clicked.connect(lambda: export_table(self, self.table, "movimientos.csv"))
        for w in (b_edit, b_del, b_csv):
            top.addWidget(w)
        lay.addLayout(top)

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

    def delete_selected(self):
        rid = selected_id(self.table)
        if rid is None:
            info(self, "Eliminar", "Selecciona primero un movimiento de la lista.")
            return
        if confirm(self, "Eliminar movimiento", "¿Seguro que quieres eliminar este movimiento?", "Sí, eliminar"):
            self.state.book.delete("transactions", rid)
            self.state.changed()
