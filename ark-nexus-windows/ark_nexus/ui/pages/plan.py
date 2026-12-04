"""Mi plan: presupuesto, regla 50/30/20, metas de ahorro y colchón de emergencia."""
import math
from datetime import date

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QProgressBar, QTabWidget, QVBoxLayout, QWidget

from ...core import reports as R
from ...core.fmt import fmt_date, money, pct
from ..widgets import FormDialog, KpiCard, bar_text, button, confirm, fill_table, info, label, make_table, selected_id, page_title


class PlanPage(QWidget):
    def __init__(self, state):
        super().__init__()
        self.state = state
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)
        lay.addWidget(page_title("Mi plan", "target"))
        lay.addWidget(label("Tu estructura de administración personal: cuánto puedes gastar, cómo repartir "
                            "tu dinero y para qué estás ahorrando.", "muted", wrap=True))
        self.emergency = KpiCard("Colchón de emergencia")
        lay.addWidget(self.emergency)
        tabs = QTabWidget()
        lay.addWidget(tabs, 1)
        tabs.addTab(self._budget_tab(), "Presupuesto del mes")
        tabs.addTab(self._rule_tab(), "Regla 50/30/20")
        tabs.addTab(self._goals_tab(), "Metas de ahorro")

    # ---------- presupuesto ----------
    def _budget_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label("Define cuánto quieres gastar al mes por categoría y mira cómo vas.", "muted"))
        bar = QHBoxLayout()
        b = button("Definir presupuesto", "primary")
        b.clicked.connect(self.set_budget)
        bar.addWidget(b)
        bar.addStretch()
        lay.addLayout(bar)
        self.budget_table = make_table(["Categoría", "Presupuesto", "Gastado", "Disponible", "Uso"], stretch_col=0)
        lay.addWidget(self.budget_table, 1)
        return w

    def set_budget(self):
        b = self.state.book
        cats = [(c["name"], c["id"]) for c in b.list_categories("expense")]
        vals = FormDialog.ask(self, "Definir presupuesto", [
            dict(key="id", label="Categoría", type="choice", choices=cats),
            dict(key="budget", label="Presupuesto mensual (0 = quitar)", type="money")], None, b.decimals, b.symbol)
        if vals:
            b.update_category(vals["id"], monthly_budget=vals["budget"])
            self.state.changed()

    # ---------- 50/30/20 ----------
    def _rule_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label("Una guía simple: 50% de tus ingresos para necesidades, 30% para deseos y 20% para "
                            "ahorro. Es una referencia, no una obligación.", "muted", wrap=True))
        grid = QGridLayout()
        grid.setSpacing(10)
        self.rule_rows = {}
        for i, (key, name, goal) in enumerate((("need", "Necesidades", 50), ("want", "Deseos", 30), ("save", "Ahorro", 20))):
            title = label(f"{name} (meta {goal}%)", "h2")
            bar = QProgressBar()
            bar.setTextVisible(False)
            detail = label("", "muted")
            grid.addWidget(title, i, 0)
            grid.addWidget(bar, i, 1)
            grid.addWidget(detail, i, 2)
            self.rule_rows[key] = (bar, detail, goal)
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)
        self.rule_note = label("", "muted", wrap=True)
        lay.addWidget(self.rule_note)
        lay.addStretch()
        return w

    # ---------- metas ----------
    def _goals_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label("Ahorra con un propósito: viaje, fondo de emergencia, equipo, matrícula…", "muted"))
        bar = QHBoxLayout()
        for text, fn, role in (("+ Nueva meta", self.add_goal, "primary"), ("Aportar", self.contribute, None),
                               ("Editar", self.edit_goal, None), ("Eliminar", self.del_goal, None)):
            b = button(text, role)
            b.clicked.connect(fn)
            bar.addWidget(b)
        bar.addStretch()
        lay.addLayout(bar)
        self.goal_table = make_table(["Meta", "Ahorrado", "Objetivo", "Avance", "Fecha límite", "Sugerido al mes"],
                                     stretch_col=0)
        lay.addWidget(self.goal_table, 1)
        return w

    def _goal_fields(self):
        return [dict(key="name", label="Nombre de la meta", type="text", required=True),
                dict(key="target", label="Objetivo", type="money", positive=True),
                dict(key="saved", label="Ya ahorrado", type="money"),
                dict(key="deadline", label="Fecha límite", type="date_opt")]

    def add_goal(self):
        b = self.state.book
        vals = FormDialog.ask(self, "Nueva meta", self._goal_fields(), None, b.decimals, b.symbol)
        if vals:
            b.insert("goals", vals)
            self.state.changed()

    def edit_goal(self):
        rid = selected_id(self.goal_table)
        if rid is None:
            return info(self, "Editar", "Selecciona primero una meta.")
        b = self.state.book
        vals = FormDialog.ask(self, "Editar meta", self._goal_fields(), dict(b.get("goals", rid)), b.decimals, b.symbol)
        if vals:
            b.update("goals", rid, vals)
            self.state.changed()

    def contribute(self):
        rid = selected_id(self.goal_table)
        if rid is None:
            return info(self, "Aportar", "Selecciona primero una meta.")
        b = self.state.book
        vals = FormDialog.ask(self, "Aportar a la meta", [dict(key="amt", label="Monto a sumar", type="money", positive=True)],
                              None, b.decimals, b.symbol)
        if vals:
            g = b.get("goals", rid)
            b.update("goals", rid, {"saved": g["saved"] + vals["amt"]})
            self.state.changed()

    def del_goal(self):
        rid = selected_id(self.goal_table)
        if rid is None:
            return info(self, "Eliminar", "Selecciona primero una meta.")
        if confirm(self, "Eliminar meta", "¿Eliminar esta meta?", "Sí, eliminar"):
            self.state.book.delete("goals", rid)
            self.state.changed()

    # ---------- refresco ----------
    def refresh(self):
        b = self.state.book
        if not b:
            return
        t = date.today()
        d1, d2 = R.month_bounds(t.year, t.month)
        em = R.emergency_months(b)
        if em is None:
            self.emergency.set("—", "Registra algunos gastos para calcularlo. Meta recomendada: 3 a 6 meses.")
        else:
            self.emergency.set(f"{em:.1f} meses".replace(".", ","),
                               "Tu dinero disponible cubre ese tiempo de gastos. Meta recomendada: 3 a 6 meses.")

        st = R.budget_status(b, d1, d2)
        fill_table(self.budget_table, [[s["name"], money(s["budget"]), money(s["spent"]), money(s["budget"] - s["spent"]),
                                        ("⚠ " if s["pct"] > 100 else "") + f"{bar_text(min(s['pct'], 100))} {s['pct']:.0f}%"]
                                       for s in st], right=(1, 2, 3))

        split = R.bucket_split(b, d1, d2)
        for key, (bar, detail, goal) in self.rule_rows.items():
            v = split[key]
            if v["pct"] is None:
                bar.setValue(0)
                detail.setText(f"{money(v['amount'])}  ·  sin ingresos este mes")
            else:
                bar.setValue(int(min(100, v["pct"] / goal * 100)))
                detail.setText(f"{money(v['amount'])}  ·  {pct(v['pct'], False)} de tus ingresos")
        note = "Calculado con los movimientos de este mes."
        if split["unclassified"] > 0:
            note += f" {money(split['unclassified'])} de gastos no tienen grupo (edita la categoría para asignarlo)."
        self.rule_note.setText(note)

        goals = b.all("goals")
        rows = []
        for g in goals:
            prog = (g["saved"] / g["target"] * 100) if g["target"] else 0
            sug = "—"
            if g["deadline"] and g["saved"] < g["target"]:
                days = (date.fromisoformat(g["deadline"]) - t).days
                months = max(1, math.ceil(days / 30)) if days > 0 else 1
                sug = money((g["target"] - g["saved"]) / months)
            rows.append([g["name"], money(g["saved"]), money(g["target"]), f"{bar_text(min(prog, 100))} {prog:.0f}%",
                         fmt_date(g["deadline"]), sug])
        fill_table(self.goal_table, rows, [g["id"] for g in goals], right=(1, 2, 5))
