import html
import re

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QTextBrowser, QVBoxLayout, QWidget

from ...core import ai
from .. import theme
from ..widgets import button, info, label, page_title

SUGGESTIONS = ["¿Cómo registro un gasto?", "¿Cómo voy este mes?", "¿En qué gasto más?",
               "¿Cómo puedo ahorrar más?", "¿Qué es el patrimonio neto?", "¿Qué es el interés compuesto?"]
WELCOME = ("Hola, soy el asistente de ARK NEXUS. Puedo explicarte cómo usar la app, comentar tus números y también "
           "conversar o resolver dudas de cualquier tema (cuentas, ahorro, deudas, estudio…). "
           "Todo se procesa en tu computador con Ollama; nada sale a internet.")


class ChatWorker(QThread):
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
            for c in ai.stream_chat(self.host, self.model, self.messages):
                if self._stop:
                    break
                self.chunk.emit(c)
        except ai.AIError as e:
            self.failed.emit(str(e))
            return
        except Exception as e:  # noqa: BLE001
            self.failed.emit(f"Error inesperado: {e}")
            return
        if not self._stop:
            self.done.emit()


def to_html(text):
    t = html.escape(text).replace("\n", "<br>")
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)


class AsistentePage(QWidget):
    def __init__(self, state):
        super().__init__()
        self.state = state
        self.history, self.display, self.worker, self._zombies = [], [("assistant", WELCOME)], None, []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(10)
        head = QHBoxLayout()
        head.addWidget(page_title("Asistente IA", "sparkles"))
        head.addStretch()
        self.status = label("", "muted")
        head.addWidget(self.status)
        test = button("Probar conexión")
        test.clicked.connect(self.test_connection)
        clear = button("Nueva conversación")
        clear.clicked.connect(self.reset)
        head.addWidget(test)
        head.addWidget(clear)
        lay.addLayout(head)

        self.view = QTextBrowser()
        lay.addWidget(self.view, 1)

        chips = QHBoxLayout()
        for q in SUGGESTIONS:
            b = button(q)
            b.clicked.connect(lambda _=False, text=q: self.ask(text))
            chips.addWidget(b)
        chips.addStretch()
        lay.addLayout(chips)

        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Escribe tu pregunta y pulsa Enter…")
        self.input.returnPressed.connect(lambda: self.ask(self.input.text()))
        self.send_btn = button("Enviar", "primary")
        self.send_btn.clicked.connect(lambda: self.ask(self.input.text()))
        self.stop_btn = button("Detener")
        self.stop_btn.clicked.connect(self.stop)
        self.stop_btn.setEnabled(False)
        row.addWidget(self.input, 1)
        row.addWidget(self.send_btn)
        row.addWidget(self.stop_btn)
        lay.addLayout(row)
        state.theme_changed.connect(self._render)
        state.profile_changed.connect(self.reset)
        self._render()

    # ---------- utilidades ----------
    def _render(self):
        pal = theme.palette()
        parts = []
        for role, text in self.display:
            who, color = ("Tú", pal["muted"]) if role == "user" else ("Asistente", pal["accent"])
            parts.append(f"<p><b style='color:{color}'>{who}</b><br>{to_html(text) or '…'}</p>")
        self.view.setHtml("".join(parts))
        sb = self.view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def refresh(self):
        s = self.state.settings
        self.status.setText(f"Modelo: {s.ai_model}")

    def reset(self):
        self.stop()
        self.history, self.display = [], [("assistant", WELCOME)]
        self._render()

    def test_connection(self):
        s = self.state.settings
        try:
            models = ai.list_models(s.ai_host)
        except ai.AIError as e:
            return info(self, "Sin conexión", str(e))
        msg = "Ollama está activo.\n\nModelos instalados:\n" + ("\n".join("• " + m for m in models) or "(ninguno)")
        if s.ai_model not in models:
            msg += f"\n\nOjo: el modelo elegido «{s.ai_model}» no está instalado. Cámbialo en Ajustes o instálalo con: ollama pull {s.ai_model}"
        info(self, "Conexión con Ollama", msg)

    # ---------- chat ----------
    def ask(self, text):
        text = text.strip()
        if not text or (self.worker and self.worker.isRunning()):
            return
        self.input.clear()
        s = self.state.settings
        messages = ai.build_messages(self.state.book, self.history, text)   # se arma aquí (hilo principal)
        self.display += [("user", text), ("assistant", "")]
        self.history.append({"role": "user", "content": text})
        self._render()
        self.worker = ChatWorker(s.ai_host, s.ai_model, messages)
        self.worker.chunk.connect(self._on_chunk)
        self.worker.failed.connect(self._on_failed)
        self.worker.done.connect(self._on_done)
        self.send_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.worker.start()

    def _on_chunk(self, c):
        role, text = self.display[-1]
        self.display[-1] = (role, text + c)
        self._render()

    def _on_failed(self, msg):
        self.display[-1] = ("assistant", "⚠ " + msg)
        self.history.pop()          # no guardar la pregunta fallida
        self._finish()

    def _on_done(self):
        self.history.append({"role": "assistant", "content": self.display[-1][1]})
        self._finish()

    def _finish(self):
        self._render()
        self.send_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def stop(self):
        w = self.worker
        if not (w and w.isRunning()):
            return
        for sig in (w.chunk, w.failed, w.done):      # que no lleguen más textos de este hilo
            try:
                sig.disconnect()
            except (RuntimeError, TypeError):
                pass
        w.stop()
        if not w.wait(1500):
            self._zombies.append(w)                  # sigue esperando a Ollama; lo guardamos para que no se destruya
        partial = self.display[-1][1]
        if partial:
            self.history.append({"role": "assistant", "content": partial})
        else:
            self.history.pop()
        self._finish()

    def shutdown(self):
        self.stop()
        for z in self._zombies:
            z.terminate()
            z.wait(500)
