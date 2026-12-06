from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QTabWidget, QVBoxLayout, QWidget

from ...core.db import ACCOUNT_TYPES, BUCKETS
from ...core.fmt import money
from ..widgets import FormDialog, button, confirm, fill_table, info, label, make_table, selected_id, page_title


class CuentasPage(QWidget):
    def __init__(self, state):
        super().__init__()
        self.state = state
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)
        lay.addWidget(page_title("Cuentas y categorías", "wallet"))
        tabs = QTabWidget()
        lay.addWidget(tabs, 1)
        tabs.addTab(self._accounts_tab(), "Mis cuentas")
        tabs.addTab(self._categories_tab(), "Categorías")

    # ---------- cuentas ----------
    def _accounts_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label("Dónde guardas tu dinero: efectivo, bancos, tarjetas… El saldo se calcula solo "
                            "con tus movimientos.", "muted", wrap=True))
        bar = QHBoxLayout()
        for text, fn, role in (("+ Nueva cuenta", self.add_account, "primary"), ("Editar", self.edit_account, None),
                               ("Archivar / Reactivar", self.toggle_archive, None), ("Eliminar", self.del_account, None)):
            b = button(text, role)
            b.clicked.connect(fn)
            bar.addWidget(b)
        bar.addStretch()
        self.show_arch = QCheckBox("Mostrar archivadas")
        self.show_arch.toggled.connect(self.refresh)
        bar.addWidget(self.show_arch)
        lay.addLayout(bar)
        self.acc_table = make_table(["Cuenta", "Tipo", "Saldo inicial", "Saldo actual", "Estado"], stretch_col=0)
        self.acc_table.doubleClicked.connect(self.edit_account)
        lay.addWidget(self.acc_table, 1)
        self.acc_total = label("", "muted")
        lay.addWidget(self.acc_total)
        return w

    def _acc_fields(self):
        return [dict(key="name", label="Nombre", type="text", required=True),
                dict(key="type", label="Tipo", type="choice", choices=[(v, k) for k, v in ACCOUNT_TYPES.items()]),
                dict(key="initial_balance", label="Saldo inicial", type="money", allow_negative=True),
                dict(key="notes", label="Notas", type="note")]

    def _save_account(self, vals, rid=None):
        try:
            if rid is None:
                self.state.book.add_account(vals["name"], vals["type"], vals["initial_balance"], vals["notes"])
            else:
                self.state.book.update_account(rid, **vals)
        except ValueError as e:
            info(self, "No se pudo guardar", str(e))
            return
        self.state.changed()

    def add_account(self):
        b = self.state.book
        vals = FormDialog.ask(self, "Nueva cuenta", self._acc_fields(), None, b.decimals, b.symbol)
        if vals:
            self._save_account(vals)

    def edit_account(self, *_):
        rid = selected_id(self.acc_table)
        if rid is None:
            return info(self, "Editar", "Selecciona primero una cuenta.")
        b = self.state.book
        vals = FormDialog.ask(self, "Editar cuenta", self._acc_fields(), dict(b.get("accounts", rid)),
                              b.decimals, b.symbol)
        if vals:
            self._save_account(vals, rid)

    def toggle_archive(self):
        rid = selected_id(self.acc_table)
        if rid is None:
            return info(self, "Archivar", "Selecciona primero una cuenta.")
        acc = self.state.book.get("accounts", rid)
        self.state.book.update_account(rid, archived=0 if acc["archived"] else 1)
        self.state.changed()

    def del_account(self):
        rid = selected_id(self.acc_table)
        if rid is None:
            return info(self, "Eliminar", "Selecciona primero una cuenta.")
        if not confirm(self, "Eliminar cuenta", "¿Eliminar esta cuenta?", "Sí, eliminar"):
            return
        try:
            self.state.book.delete_account(rid)
        except ValueError as e:
            return info(self, "No se puede eliminar", str(e))
        self.state.changed()

    # ---------- categorias ----------
    def _categories_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label("Para clasificar ingresos y gastos. El «grupo» alimenta la regla 50/30/20 y el "
                            "presupuesto mensual se mide en «Mi plan».", "muted", wrap=True))
        bar = QHBoxLayout()
        for text, fn, role in (("+ Nueva categoría", self.add_cat, "primary"), ("Editar", self.edit_cat, None),
                               ("Eliminar", self.del_cat, None)):
            b = button(text, role)
            b.clicked.connect(fn)
            bar.addWidget(b)
        bar.addStretch()
        lay.addLayout(bar)
        self.cat_table = make_table(["Categoría", "Tipo", "Grupo", "Presupuesto mensual"], stretch_col=0)
        self.cat_table.doubleClicked.connect(self.edit_cat)
        lay.addWidget(self.cat_table, 1)
        return w

    def _cat_fields(self, kind):
        f = [dict(key="name", label="Nombre", type="text", required=True)]
        if kind == "expense":
            f.append(dict(key="bucket", label="Grupo 50/30/20", type="choice",
                          choices=[("Necesidad", "need"), ("Deseo", "want"), ("Ahorro", "save")]))
            f.append(dict(key="monthly_budget", label="Presupuesto mensual (0 = sin límite)", type="money"))
        return f

    def add_cat(self):
        b = self.state.book
        kind = FormDialog.ask(self, "Nueva categoría", [dict(key="kind", label="¿De qué tipo?", type="choice",
                              choices=[("Gasto", "expense"), ("Ingreso", "income")])])
        if not kind:
            return
        vals = FormDialog.ask(self, "Nueva categoría", self._cat_fields(kind["kind"]), None, b.decimals, b.symbol)
        if vals:
            try:
                b.add_category(vals["name"], kind["kind"], vals.get("monthly_budget", 0), vals.get("bucket", ""))
            except ValueError as e:
                return info(self, "No se pudo guardar", str(e))
            self.state.changed()

    def edit_cat(self, *_):
        rid = selected_id(self.cat_table)
        if rid is None:
            return info(self, "Editar", "Selecciona primero una categoría.")
        b = self.state.book
        cat = b.get("categories", rid)
        vals = FormDialog.ask(self, "Editar categoría", self._cat_fields(cat["kind"]), dict(cat), b.decimals, b.symbol)
        if vals:
            try:
                b.update_category(rid, **vals)
            except ValueError as e:
                return info(self, "No se pudo guardar", str(e))
            self.state.changed()

    def del_cat(self):
        rid = selected_id(self.cat_table)
        if rid is None:
            return info(self, "Eliminar", "Selecciona primero una categoría.")
        if confirm(self, "Eliminar categoría", "Los movimientos de esta categoría se conservarán como "
                   "«Sin categoría». ¿Continuar?", "Sí, eliminar"):
            self.state.book.delete("categories", rid)
            self.state.changed()

    def refresh(self, *_):
        b = self.state.book
        if not b:
            return
        accs = b.list_accounts(self.show_arch.isChecked())
        fill_table(self.acc_table, [[a["name"], ACCOUNT_TYPES.get(a["type"], a["type"]), money(a["initial_balance"]),
                                     money(a["balance"]), "Archivada" if a["archived"] else "Activa"]
                                    for a in accs], [a["id"] for a in accs], right=(2, 3))
        self.acc_total.setText(f"Total en cuentas activas: {money(b.totals()['cash'])}")
        cats = b.list_categories()
        fill_table(self.cat_table, [[c["name"], "Ingreso" if c["kind"] == "income" else "Gasto",
                                     BUCKETS.get(c["bucket"], "—"),
                                     money(c["monthly_budget"]) if c["monthly_budget"] else "—"] for c in cats],
                   [c["id"] for c in cats], right=(3,))
