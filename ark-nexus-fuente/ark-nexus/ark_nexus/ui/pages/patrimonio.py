"""Activos y pasivos comparten la misma pantalla de lista editable."""
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from ...core.db import ASSET_KINDS, LIABILITY_KINDS
from ...core.fmt import fmt_date, money
from ..widgets import FormDialog, button, confirm, fill_table, info, label, make_table, selected_id, page_title


class ListCrudPage(QWidget):
    def __init__(self, state, table, title, subtitle, headers, fields, row_fn, total_fn, right=()):
        super().__init__()
        self.state, self.table_name = state, table
        self.fields, self.row_fn, self.total_fn, self.right = fields, row_fn, total_fn, right
        self.title = title
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)
        lay.addWidget(page_title(title, "trend-up" if table == "assets" else "trend-down"))
        lay.addWidget(label(subtitle, "muted", wrap=True))
        bar = QHBoxLayout()
        for text, fn, role in (("+ Agregar", self.add, "primary"), ("Editar", self.edit, None),
                               ("Eliminar", self.remove, None)):
            b = button(text, role)
            b.clicked.connect(fn)
            bar.addWidget(b)
        bar.addStretch()
        lay.addLayout(bar)
        self.table = make_table(headers, stretch_col=0)
        self.table.doubleClicked.connect(self.edit)
        lay.addWidget(self.table, 1)
        self.total = label("", "h2")
        lay.addWidget(self.total)

    def _fields(self):
        """Los campos pueden depender del perfil abierto (p. ej. la lista de cuentas)."""
        return self.fields(self.state.book) if callable(self.fields) else self.fields

    @staticmethod
    def _clean(vals):
        if "account_id" in vals and not vals["account_id"]:
            vals["account_id"] = None       # 0 = «Sin definir»
        return vals

    def add(self):
        b = self.state.book
        vals = FormDialog.ask(self, "Agregar", self._fields(), None, b.decimals, b.symbol)
        if vals:
            b.insert(self.table_name, self._clean(vals))
            self.state.changed()

    def edit(self, *_):
        rid = selected_id(self.table)
        if rid is None:
            return info(self, "Editar", "Selecciona primero un elemento de la lista.")
        b = self.state.book
        vals = FormDialog.ask(self, "Editar", self._fields(), dict(b.get(self.table_name, rid)), b.decimals, b.symbol)
        if vals:
            b.update(self.table_name, rid, self._clean(vals))
            self.state.changed()

    def remove(self):
        rid = selected_id(self.table)
        if rid is None:
            return info(self, "Eliminar", "Selecciona primero un elemento de la lista.")
        if confirm(self, "Eliminar", "¿Eliminar este elemento?", "Sí, eliminar"):
            self.state.book.delete(self.table_name, rid)
            self.state.changed()

    def refresh(self):
        b = self.state.book
        if not b:
            return
        rows = b.all(self.table_name)
        fill_table(self.table, [self.row_fn(r) for r in rows], [r["id"] for r in rows], self.right)
        self.total.setText(self.total_fn(b, rows))


def make_assets_page(state):
    fields = [dict(key="name", label="Nombre", type="text", required=True),
              dict(key="kind", label="Tipo", type="choice", choices=[(k, k) for k in ASSET_KINDS]),
              dict(key="value", label="Valor actual", type="money"),
              dict(key="acquired_on", label="Fecha de adquisición", type="date_opt"),
              dict(key="notes", label="Notas", type="note")]
    return ListCrudPage(
        state, "assets", "Activos",
        "Lo que posees y tiene valor: vehículo, inmueble, equipos, inversiones, dinero que te deben… "
        "(el dinero de tus cuentas ya se cuenta aparte).",
        ["Activo", "Tipo", "Valor", "Adquirido", "Notas"], fields,
        lambda r: [r["name"], r["kind"], money(r["value"]), fmt_date(r["acquired_on"]), r["notes"] or ""],
        lambda b, rows: f"Total activos (sin contar cuentas): {money(sum(r['value'] for r in rows))}",
        right=(2,))


def make_liabilities_page(state):
    def fields(book):
        accounts = [("Sin definir", 0)] + [(a["name"], a["id"]) for a in book.list_accounts()]
        return [dict(key="name", label="Nombre", type="text", required=True),
                dict(key="kind", label="Tipo", type="choice", choices=[(k, k) for k in LIABILITY_KINDS]),
                dict(key="balance", label="Saldo pendiente", type="money"),
                dict(key="interest_rate", label="Interés anual", type="percent"),
                dict(key="monthly_payment", label="Cuota mensual", type="money"),
                dict(key="due_day", label="Día de pago del mes", type="int", min=0, max=31, zero_text="Sin definir"),
                dict(key="account_id", label="Cuenta desde la que pagas", type="choice", choices=accounts),
                dict(key="notes", label="Notas", type="note")]

    def account_name(r):
        if not r["account_id"]:
            return "—"
        acc = state.book.get("accounts", r["account_id"])
        return acc["name"] if acc else "—"

    return ListCrudPage(
        state, "liabilities", "Pasivos",
        "Lo que debes: tarjetas, préstamos, hipoteca, deudas con personas… Mantén el saldo actualizado. "
        "Con el día de pago y la cuenta, la app te recuerda cada pago antes de que venza.",
        ["Deuda", "Tipo", "Saldo", "Interés anual", "Cuota mensual", "Día de pago", "Cuenta de pago"], fields,
        lambda r: [r["name"], r["kind"], money(r["balance"]), f"{r['interest_rate']:.1f}%".replace(".", ","),
                   money(r["monthly_payment"]), r["due_day"] or "—", account_name(r)],
        lambda b, rows: (f"Total deudas: {money(sum(r['balance'] for r in rows))}  ·  "
                         f"Cuotas al mes: {money(sum(r['monthly_payment'] or 0 for r in rows))}"),
        right=(2, 3, 4))
