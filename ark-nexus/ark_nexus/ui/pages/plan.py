"""Mi plan: presupuesto, regla 50/30/20, metas de ahorro y colchón de emergencia."""
import math
from datetime import date
from urllib.parse import urlsplit

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QPlainTextEdit, QProgressBar,
                               QScrollArea, QTabWidget, QVBoxLayout, QWidget)

from ...core import ai, ai_plan, reports as R
from ...core.fmt import fmt_date, money, pct
from ...core.recommendations import build_recommendations
from ..widgets import FormDialog, KpiCard, bar_text, button, confirm, fill_table, info, label, make_table, selected_id, page_title


class PlanWorker(QThread):
    chunk = Signal(str)
    failed = Signal(str)
    done = Signal()

    def __init__(self, host, model, messages):
        super().__init__()
        self.host, self.model, self.messages = host, model, messages
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        try:
            for text in ai.stream_chat(self.host, self.model, self.messages, timeout=180):
                if self._stop:
                    break
                self.chunk.emit(text)
        except Exception as exc:  # noqa: BLE001
            if not self._stop:
                self.failed.emit(str(exc))
            return
        if not self._stop:
            self.done.emit()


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
        tabs.addTab(self._recommendations_tab(), "Sugerencias")
        tabs.addTab(self._ai_plan_tab(), "Plan con IA")
        self._plan_worker = None
        self._plan_zombies = []
        self.state.data_changed.connect(self._clear_recommendations)
        self.state.profile_changed.connect(self._cancel_plan_for_profile_change)
        self.state.data_changed.connect(self._cancel_plan_for_data_change)

    def _ai_plan_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label("Crea un borrador educativo de cuatro semanas con los registros recientes del perfil. "
                            "Solo se genera cuando lo pides y revisas el aviso de privacidad.", "muted", wrap=True))
        self.ai_plan_button = button("Crear plan personalizado con IA", "primary")
        self.ai_plan_button.clicked.connect(self.generate_ai_plan)
        lay.addWidget(self.ai_plan_button)
        self.ai_plan_status = label("El plan usa Ollama y no modifica ni guarda tus registros.", "muted", wrap=True)
        lay.addWidget(self.ai_plan_status)
        self.ai_plan_output = QPlainTextEdit()
        self.ai_plan_output.setReadOnly(True)
        self.ai_plan_output.setPlaceholderText("Tu borrador aparecerá aquí. Puedes revisarlo y decidir qué sugerencias te sirven.")
        lay.addWidget(self.ai_plan_output, 1)
        return w

    def generate_ai_plan(self):
        if not self.state.book:
            return
        if self._plan_worker and self._plan_worker.isRunning():
            return
        settings = self.state.settings
        host = settings.ai_host.strip() or "http://127.0.0.1:11434"
        try:
            hostname = (urlsplit(host).hostname or "").lower()
        except ValueError:
            hostname = ""
        destination = "en tu equipo" if hostname in {"localhost", "127.0.0.1", "::1"} else f"en {host}"
        if not confirm(self, "Crear un plan personalizado",
                       f"Se enviarán a Ollama {destination} totales mensuales, categorías y presupuestos, y resúmenes "
                       "de metas, deudas y ahorro. No se incluyen nombres de cuentas ni movimientos individuales. "
                       "Si el destino no es local, esos totales salen de este equipo. El modelo puede equivocarse; "
                       "el borrador no cambia ni guarda tus datos. ¿Continuar?",
                       "Enviar los totales y crear plan"):
            return
        messages = ai_plan.build_plan_messages(self.state.book)
        self.ai_plan_output.clear()
        self.ai_plan_status.setText(f"Preparando una propuesta con {settings.ai_model}…")
        self.ai_plan_button.setEnabled(False)
        worker = PlanWorker(host, settings.ai_model, messages)
        self._plan_worker = worker
        worker.chunk.connect(self._append_plan_chunk)
        worker.failed.connect(self._plan_failed)
        worker.done.connect(self._plan_done)
        worker.finished.connect(lambda w=worker: self._clear_plan_worker(w))
        worker.start()

    def _append_plan_chunk(self, text):
        cursor = self.ai_plan_output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(text)
        self.ai_plan_output.setTextCursor(cursor)

    def _plan_failed(self, message):
        self.ai_plan_status.setText("No se pudo crear el borrador. Revisa la conexión y el modelo de Ollama.")
        self.ai_plan_button.setEnabled(True)
        if self.isVisible():
            info(self, "No se pudo crear el plan", message)
        else:
            self.ai_plan_status.setText(f"No se pudo crear el borrador: {message}")

    def _plan_done(self):
        if self.ai_plan_output.toPlainText().strip():
            self.ai_plan_status.setText("Borrador listo. Comprueba que los registros estén completos antes de usarlo.")
        else:
            self.ai_plan_status.setText("Ollama no devolvió contenido. Puedes intentarlo de nuevo.")
        self.ai_plan_button.setEnabled(True)

    def _clear_plan_worker(self, worker):
        if self._plan_worker is worker:
            self._plan_worker = None
        worker.deleteLater()

    def _cancel_plan(self, reason):
        worker = self._plan_worker
        if worker and worker.isRunning():
            for signal in (worker.chunk, worker.failed, worker.done):
                try:
                    signal.disconnect()
                except (RuntimeError, TypeError):
                    pass
            worker.stop()
            if not worker.wait(1000):
                self._plan_zombies.append(worker)
        self._plan_worker = None
        self.ai_plan_button.setEnabled(True)
        self.ai_plan_output.clear()
        self.ai_plan_status.setText(reason)

    def _cancel_plan_for_profile_change(self):
        if self._plan_worker and self._plan_worker.isRunning():
            self._cancel_plan("Se cambió de perfil; inicia otra propuesta para usar sus datos actuales.")

    def _cancel_plan_for_data_change(self):
        if self._plan_worker and self._plan_worker.isRunning():
            self._cancel_plan("Los registros cambiaron durante la propuesta. Vuelve a generarla con los datos actuales.")

    def shutdown(self):
        self._cancel_plan("")
        for worker in self._plan_zombies:
            worker.terminate()
            worker.wait(500)

    # ---------- sugerencias ----------
    def _recommendations_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label("Recibe ideas para organizar tu presupuesto, ahorro y metas. Las sugerencias son "
                            "orientativas y no hacen cambios en tus cuentas ni movimientos.", "muted", wrap=True))
        self.recommend_button = button("Crear sugerencias con mis datos", "primary")
        self.recommend_button.clicked.connect(self.generate_recommendations)
        lay.addWidget(self.recommend_button)

        self.recommendations_area = QScrollArea()
        self.recommendations_area.setWidgetResizable(True)
        self.recommendations_area.setFrameShape(QFrame.Shape.NoFrame)
        self.recommendations_body = QWidget()
        self.recommendations_layout = QVBoxLayout(self.recommendations_body)
        self.recommendations_layout.setContentsMargins(0, 8, 0, 8)
        self.recommendations_layout.setSpacing(12)
        self.recommendations_hint = label("Al continuar, la app revisa los totales de ingresos y gastos de los "
                                          "últimos tres meses completos, tus presupuestos, saldos de ahorro y deudas "
                                          "registradas en este perfil. La información se procesa localmente.",
                                          "muted", wrap=True)
        self.recommendations_layout.addWidget(self.recommendations_hint)
        self.recommendations_layout.addStretch()
        self.recommendations_area.setWidget(self.recommendations_body)
        lay.addWidget(self.recommendations_area, 1)
        return w

    def generate_recommendations(self):
        if not self.state.book:
            return
        if not confirm(self, "Crear sugerencias",
                       "ARK NEXUS revisará localmente los totales de ingresos y gastos de los últimos tres meses "
                       "completos, tus presupuestos, saldos de ahorro y deudas registradas en este perfil. "
                       "No enviará estos datos a internet ni cambiará tus registros. ¿Continuar?",
                       "Sí, continuar"):
            return
        while self.recommendations_layout.count():
            item = self.recommendations_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        for recommendation in build_recommendations(self.state.book):
            self.recommendations_layout.addWidget(label(recommendation["title"], "h2", wrap=True))
            self.recommendations_layout.addWidget(label(recommendation["detail"], "muted", wrap=True))
        self.recommendations_layout.addStretch()

    def _clear_recommendations(self):
        if not hasattr(self, "recommendations_layout"):
            return
        while self.recommendations_layout.count():
            item = self.recommendations_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.recommendations_hint = label("Tus datos cambiaron. Genera de nuevo las sugerencias para revisar "
                                          "la información actualizada.", "muted", wrap=True)
        self.recommendations_layout.addWidget(self.recommendations_hint)
        self.recommendations_layout.addStretch()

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
