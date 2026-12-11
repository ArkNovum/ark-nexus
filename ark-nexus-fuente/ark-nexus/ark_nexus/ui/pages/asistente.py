import html
import re

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QThread, Signal, Qt, QTimer
from PySide6.QtWidgets import (QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit, QScrollArea,
                               QSizePolicy, QVBoxLayout, QWidget)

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

        self.view = QScrollArea()
        self.view.setWidgetResizable(True)
        self.view.setFrameShape(QFrame.Shape.NoFrame)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.chat_content = QWidget()
        self.chat_layout = QVBoxLayout(self.chat_content)
        self.chat_layout.setContentsMargins(12, 10, 12, 10)
        self.chat_layout.setSpacing(2)
        self.chat_layout.addStretch(1)
        self.view.setWidget(self.chat_content)
        self._bubble_widgets = []
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(70)
        self._resize_timer.timeout.connect(self._sync_bubble_widths)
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
        self.input.setObjectName("chatComposer")
        self.input.setPlaceholderText("Escribe tu pregunta y pulsa Enter…")
        self.input.returnPressed.connect(lambda: self.ask(self.input.text()))
        self.send_btn = button("Enviar", "primary")
        self.send_btn.setObjectName("chatSend")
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
        scroll = self.view.verticalScrollBar()
        stick_to_bottom = scroll.value() >= scroll.maximum() - 8
        if len(self._bubble_widgets) != len(self.display):
            while self.chat_layout.count() > 1:
                item = self.chat_layout.takeAt(0)
                row = item.layout()
                if row:
                    while row.count():
                        child = row.takeAt(0)
                        if child.widget():
                            child.widget().deleteLater()
                    row.deleteLater()
            self._bubble_widgets = [self._make_bubble(role, text) for role, text in self.display]
        else:
            for (bubble, heading, message), (role, text) in zip(self._bubble_widgets, self.display):
                self._update_bubble(bubble, heading, message, role, text, pal)
        self._sync_bubble_widths()
        self.chat_content.adjustSize()
        if stick_to_bottom:
            QTimer.singleShot(0, lambda: scroll.setValue(scroll.maximum()))

    def _make_bubble(self, role, text):
        bubble = QFrame()
        bubble.setObjectName("chatBubble")
        bubble.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        inner = QVBoxLayout(bubble)
        inner.setContentsMargins(14, 10, 14, 11)
        inner.setSpacing(4)
        heading, message = QLabel(), QLabel()
        message.setTextFormat(Qt.TextFormat.RichText)
        message.setWordWrap(True)
        inner.addWidget(heading)
        inner.addWidget(message)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 6)
        if role == "user":
            row.addStretch(1)
            row.addWidget(bubble)
        else:
            row.addWidget(bubble)
            row.addStretch(1)
        self.chat_layout.insertLayout(self.chat_layout.count() - 1, row)
        self._update_bubble(bubble, heading, message, role, text, theme.palette())
        effect = QGraphicsOpacityEffect(bubble)
        bubble.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", bubble)
        animation.setDuration(220)
        animation.setStartValue(0.35)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        bubble._appear_animation = animation
        animation.start()
        return bubble, heading, message

    @staticmethod
    def _update_bubble(bubble, heading, message, role, text, pal):
        is_user = role == "user"
        name = "Tú" if is_user else "Asistente"
        background = pal["accent"] if is_user else pal["surface2"]
        foreground = pal["on_accent"] if is_user else pal["text"]
        tail = "border-bottom-right-radius: 6px;" if is_user else "border-bottom-left-radius: 6px;"
        bubble.setStyleSheet(
            f"QFrame#chatBubble {{ background: {background}; color: {foreground}; "
            f"border: 1px solid {pal['border']}; border-radius: 20px; {tail} }}")
        heading.setText(name)
        heading.setStyleSheet(f"color: {foreground}; font-size: 10px; font-weight: 700; border: 0;")
        message.setText(to_html(text) or "…")
        message.setStyleSheet(f"color: {foreground}; border: 0;")

    def _sync_bubble_widths(self):
        width = max(140, int(self.view.viewport().width() * 0.76))
        for bubble, _heading, _message in self._bubble_widgets:
            bubble.setMaximumWidth(width)
        self.chat_content.adjustSize()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._resize_timer.start()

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
