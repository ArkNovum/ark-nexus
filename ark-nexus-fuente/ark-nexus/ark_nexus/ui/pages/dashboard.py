from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from ...core import reports as R
from ...core.fmt import MESES_CORTOS, fmt_date, money, month_label
from ..widgets import (BarChart, HBarChart, KpiCard, LineChart, button, card, confirm, fill_table, label, make_table,
                       page_title)
from .movimientos import run_transaction_dialog, signed_money


def due_text(d):
    when = d["due"].strftime("%d/%m")
    if d["days"] == 0:
        return f"Hoy ({when})"
    if d["days"] == 1:
        return f"Mañana ({when})"
    return f"En {d['days']} días ({when})"


def trend(ch):
    if ch is None:
        return "Sin mes anterior para comparar"
    return f"{'▲' if ch >= 0 else '▼'} {abs(ch):.1f}% vs mes anterior".replace(".", ",")


class DashboardPage(QWidget):
    def __init__(self, state):
        super().__init__()
        self.state = state
        t = date.today()
        self.year, self.month = t.year, t.month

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

        head = QHBoxLayout()
        head.addWidget(page_title("Inicio", "home"))
        head.addStretch()
        prev, nxt = button("◀", "ghost"), button("▶", "ghost")
        prev.clicked.connect(lambda: self.move(-1))
        nxt.clicked.connect(lambda: self.move(1))
        self.month_lbl = label("", "h2")
        for w in (prev, self.month_lbl, nxt):
            head.addWidget(w)
        head.addSpacing(18)
        b_in, b_out = button("+ Ingreso", "primary"), button("+ Gasto", "primary")
        b_in.clicked.connect(lambda: run_transaction_dialog(self, state, "income"))
        b_out.clicked.connect(lambda: run_transaction_dialog(self, state, "expense"))
        head.addWidget(b_in)
        head.addWidget(b_out)
        lay.addLayout(head)

        self.getting_started = QFrame()
        self.getting_started.setObjectName("card")
        start_layout = QVBoxLayout(self.getting_started)
        start_layout.setContentsMargins(16, 14, 16, 14)
        start_layout.setSpacing(8)
        start_layout.addWidget(label("Tus primeros pasos", "h2"))
        start_layout.addWidget(label("1. Elige una cuenta.  2. Registra ingresos y gastos con su categoría.  "
                                     "3. Revisa el resumen y genera el Excel cuando quieras.", "muted", wrap=True))
        start_actions = QHBoxLayout()
        first_income = button("Registrar ingreso", "primary")
        first_expense = button("Registrar gasto", "primary")
        first_income.clicked.connect(lambda: run_transaction_dialog(self, state, "income"))
        first_expense.clicked.connect(lambda: run_transaction_dialog(self, state, "expense"))
        start_actions.addWidget(first_income)
        start_actions.addWidget(first_expense)
        start_actions.addStretch()
        start_layout.addLayout(start_actions)
        lay.addWidget(self.getting_started)

        row = QHBoxLayout()
        row.setSpacing(12)
        self.k_net, self.k_in = KpiCard("Patrimonio neto"), KpiCard("Ingresos del mes")
        self.k_out, self.k_save = KpiCard("Gastos del mes"), KpiCard("Ahorro del mes")
        for k in (self.k_net, self.k_in, self.k_out, self.k_save):
            row.addWidget(k, 1)
        lay.addLayout(row)

        r2 = QHBoxLayout()
        r2.setSpacing(12)
        self.bars = BarChart()
        self.cats = HBarChart()
        r2.addWidget(card("Ingresos vs gastos (6 meses)", self.bars), 3)
        r2.addWidget(card("En qué gastas este mes", self.cats), 2)
        lay.addLayout(r2)

        r3 = QHBoxLayout()
        r3.setSpacing(12)
        self.line = LineChart()
        self.recent = make_table(["Fecha", "Detalle", "Monto"], stretch_col=1)
        self.recent.setMinimumHeight(190)
        net_card = card("Evolución del patrimonio", self.line)
        rebuild = button("Recalcular historial", "ghost",
                         "Rehace la gráfica con tus datos actuales (útil si borraste pasivos, activos o movimientos)")
        rebuild.clicked.connect(self.rebuild_history)
        net_card.layout().addWidget(rebuild, 0, Qt.AlignmentFlag.AlignRight)
        r3.addWidget(net_card, 3)
        r3.addWidget(card("Últimos movimientos", self.recent), 2)
        lay.addLayout(r3)

        self.due_table = make_table(["Pago", "Vence", "Cuenta", "Monto"], stretch_col=0)
        self.due_table.setMinimumHeight(130)
        self.due_card = card("Pagos próximos (pasivos)", self.due_table)
        lay.addWidget(self.due_card)
        lay.addStretch()

    def rebuild_history(self):
        if confirm(self, "Recalcular historial",
                   "Se rehará la gráfica con tus movimientos, activos y pasivos actuales. Los valores que tuvieron "
                   "tus activos y pasivos en días pasados no se guardan, así que se usarán los de hoy. "
                   "No cambia ningún registro. ¿Continuar?", "Sí, recalcular"):
            self.state.book.rebuild_snapshots()
            self.state.changed()

    def move(self, delta):
        self.year, self.month = R.shift_month(self.year, self.month, delta)
        self.refresh()

    def refresh(self):
        b = self.state.book
        if not b:
            return
        self.getting_started.setVisible(not bool(b.all("transactions")))
        y, m = self.year, self.month
        self.month_lbl.setText(month_label(y, m).capitalize())
        d1, d2 = R.month_bounds(y, m)
        cur = R.summary(b, d1, d2)
        prev = R.summary(b, *R.month_bounds(*R.shift_month(y, m, -1)))
        tot = b.totals()
        self.k_net.set_money(tot["net"], f"Cuentas {money(tot['cash'])} · Activos {money(tot['assets'])} · "
                                         f"Pasivos {money(tot['liabilities'])}")
        self.k_in.set_money(cur["income"], trend(R.pct_change(cur["income"], prev["income"])))
        self.k_out.set_money(cur["expense"], trend(R.pct_change(cur["expense"], prev["expense"])))
        rate = (cur["net"] / cur["income"] * 100) if cur["income"] else None
        self.k_save.set_money(cur["net"], "Aún sin ingresos este mes" if rate is None
                              else f"Ahorras el {rate:.0f}% de lo que ingresa")

        series = R.monthly_series(b, y, m, 6)
        self.bars.set_data([MESES_CORTOS[s["month"] - 1] for s in series],
                           [("Ingresos", [s["income"] for s in series], "solid"),
                            ("Gastos", [s["expense"] for s in series], "outline")])
        cats = R.category_breakdown(b, d1, d2, "expense")[:8]
        self.cats.set_data([(c["name"], c["total"], c["budget"] or None) for c in cats])
        nw = R.net_worth_series(b, 24)
        self.line.set_data([fmt_date(p["day"])[:5] for p in nw], [p["net"] for p in nw])
        due = R.liability_reminders(b, date.today(), within_days=10)
        self.due_card.setVisible(bool(due))
        fill_table(self.due_table, [[d["name"], due_text(d), d["account"] or "Sin cuenta definida", money(d["amount"])]
                                    for d in due], right=(3,))
        rows = b.list_transactions(limit=6)
        fill_table(self.recent, [[fmt_date(r["date"])[:5], r["description"] or r["category_name"] or "—",
                                  signed_money(r["kind"], r["amount"])] for r in rows], right=(2,))
