"""Piezas reutilizables: tarjetas, gráficas dibujadas a mano, tablas y formularios."""
import math
from datetime import date

from PySide6.QtCore import (QDate, QEasingCurve, QLocale, QPoint, QPointF, QPropertyAnimation, QRectF, QSize, Qt,
                            QVariantAnimation)
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDateEdit, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QGraphicsDropShadowEffect,
                               QGraphicsOpacityEffect, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QPushButton, QSpinBox, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QToolTip, QVBoxLayout, QWidget)

from ..core import exporter
from ..core.fmt import compact, money
from . import icons, theme

ALIGN_R = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
ALIGN_L = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
ALIGN_C = Qt.AlignmentFlag.AlignCenter
# drawText() pide enteros; setTextAlignment()/setAlignment() piden el enum.
I_R, I_L, I_C = ALIGN_R.value, ALIGN_L.value, ALIGN_C.value


# ---------------------------------------------------------------- etiquetas y botones
def label(text="", role=None, wrap=False):
    lb = QLabel(text)
    if role:
        lb.setProperty("role", role)
    lb.setWordWrap(wrap)
    return lb


def button(text, role=None, tip=None, icon=None):
    """Botón con icono. icon=None → se elige solo según el texto; icon='' → sin icono."""
    name = icon if icon is not None else icons.auto_name(text)
    if name and not icons.has_icon(name):
        name = None
    shown = text
    if name:
        t = text.strip()
        if t in ("◀", "▶"):
            shown = ""
        elif t.startswith("+ "):
            shown = t[2:]
        elif t.startswith("⇄"):
            shown = t.lstrip("⇄ ")
    b = QPushButton(shown)
    if role:
        b.setProperty("role", role)
    if tip:
        b.setToolTip(tip)
    if name:
        b.setProperty("iconName", name)
        b.setIconSize(QSize(18, 18))
        icons.apply_to_button(b)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def icon_label(name, size=22, color_key="accent"):
    """QLabel con un icono que se recolorea solo al cambiar de tema (ver icons.refresh_all)."""
    lb = QLabel()
    lb.setProperty("iconName", name)
    lb.setProperty("iconPx", size)
    lb.setProperty("iconColor", color_key)
    lb.setFixedSize(size + 6, size + 6)
    lb.setAlignment(ALIGN_C)
    icons.apply_to_label(lb)
    return lb


def page_title(text, icon_name=None):
    """Título de pantalla con icono dorado delante."""
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(10)
    if icon_name and icons.has_icon(icon_name):
        h.addWidget(icon_label(icon_name, 26))
    h.addWidget(label(text, "title"))
    h.addStretch()
    return w


def card(title=None, widget=None):
    f = QFrame()
    f.setObjectName("card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(8)
    if title:
        lay.addWidget(label(title, "h2"))
    if widget is not None:
        lay.addWidget(widget)
    return f


class KpiCard(QFrame):
    """Tarjeta de cifra: el número «cuenta» hasta su valor y la tarjeta brilla al pasar el ratón."""

    def __init__(self, title):
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(2)
        lay.addWidget(label(title, "muted"))
        self.value = label("—", "kpi")
        self.sub = label("", "muted", wrap=True)
        lay.addWidget(self.value)
        lay.addWidget(self.sub)
        self._shown, self._target = 0.0, None
        self._count = QVariantAnimation(self)
        self._count.setDuration(700)
        self._count.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._count.valueChanged.connect(self._tick)
        self._shadow = None
        self._glow_anim = None

    def set(self, value, sub=""):
        self._count.stop()
        self._target = None
        self.value.setText(value)
        self.sub.setText(sub)

    def set_money(self, amount, sub=""):
        amount = float(amount or 0)
        self.sub.setText(sub)
        if self._target is not None and abs(amount - self._target) < 1e-9:
            self.value.setText(money(amount))
            return
        self._count.stop()
        start = self._shown if self._target is not None else 0.0
        self._target = amount
        self.value.setText(money(start))
        self._count.setStartValue(float(start))
        self._count.setEndValue(float(amount))
        self._count.start()

    def _tick(self, v):
        self._shown = float(v)
        self.value.setText(money(self._shown))

    # brillo suave al pasar el ratón
    def _glow(self, blur):
        if self._shadow is None:
            self._shadow = QGraphicsDropShadowEffect(self)
            self._shadow.setOffset(0, 0)
            self._shadow.setBlurRadius(0)
            self.setGraphicsEffect(self._shadow)
        c = QColor(theme.palette()["accent"])
        c.setAlpha(120)
        self._shadow.setColor(c)
        anim = QPropertyAnimation(self._shadow, b"blurRadius", self)
        anim.setDuration(220)
        anim.setStartValue(self._shadow.blurRadius())
        anim.setEndValue(float(blur))
        self._glow_anim = anim
        anim.start()

    def enterEvent(self, e):
        self._glow(26)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._glow(0)
        super().leaveEvent(e)


def confirm(parent, title, text, ok="Sí, continuar"):
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Question)
    yes = box.addButton(ok, QMessageBox.ButtonRole.AcceptRole)
    box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() is yes


def info(parent, title, text):
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Information)
    box.addButton("Entendido", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


class _Toast(QFrame):
    """Aviso flotante no bloqueante (aparece, se queda un momento y se desvanece)."""

    def __init__(self, win, text, kind):
        super().__init__(win)
        self.setObjectName("toast")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 18, 10)
        lay.setSpacing(10)
        lay.addWidget(icon_label("alert" if kind == "warn" else "check", 18))
        lb = QLabel(text)
        lb.setWordWrap(True)
        lb.setMaximumWidth(480)
        lay.addWidget(lb)

    def play(self, ms):
        win = self.parentWidget()
        self.adjustSize()
        x = max(10, (win.width() - self.width()) // 2)
        y = max(10, win.height() - self.height() - 52)
        eff = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(eff)
        fade = QPropertyAnimation(eff, b"opacity", self)
        fade.setDuration(ms)
        for k, v in ((0.0, 0.0), (0.07, 1.0), (0.88, 1.0), (1.0, 0.0)):
            fade.setKeyValueAt(k, v)
        slide = QPropertyAnimation(self, b"pos", self)
        slide.setDuration(280)
        slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        slide.setStartValue(QPoint(x, y + 18))
        slide.setEndValue(QPoint(x, y))
        self.move(x, y + 18)
        self.show()
        self.raise_()
        fade.finished.connect(self.deleteLater)
        slide.start()
        fade.start()


def notify(parent, text, kind="ok", ms=3400):
    """Mensaje rápido tipo «Guardado ✓» sin ventana emergente. Nunca lanza errores."""
    try:
        win = parent.window() if parent is not None else None
        if win is None:
            return
        old = getattr(win, "_ark_toast", None)
        if old is not None:
            try:
                old.deleteLater()
            except RuntimeError:
                pass
        t = _Toast(win, text, kind)
        win._ark_toast = t
        t.play(ms)
    except Exception:  # noqa: BLE001
        pass


class FadeStack(QStackedWidget):
    """QStackedWidget que desvanece suavemente la página nueva al cambiar."""

    def __init__(self, parent=None, duration=240):
        super().__init__(parent)
        self._dur = duration
        self._fading = None            # (widget, animación)

    def _clear_fade(self):
        if self._fading:
            w, a = self._fading
            self._fading = None
            try:
                a.stop()
                a.deleteLater()
                w.setGraphicsEffect(None)
            except RuntimeError:
                pass

    def setCurrentIndex(self, i):
        prev = self.currentIndex()
        self._clear_fade()
        super().setCurrentIndex(i)
        if i != prev and self.isVisible():
            w = self.widget(i)
            if w is None:
                return
            eff = QGraphicsOpacityEffect(w)
            eff.setOpacity(0.0)
            w.setGraphicsEffect(eff)
            a = QPropertyAnimation(eff, b"opacity", w)
            a.setDuration(self._dur)
            a.setStartValue(0.0)
            a.setEndValue(1.0)
            a.setEasingCurve(QEasingCurve.Type.OutCubic)
            a.finished.connect(self._clear_fade)
            self._fading = (w, a)
            a.start()


def bar_text(pct, width=10):
    n = max(0, min(width, round(pct / 100 * width)))
    return "█" * n + "░" * (width - n)


# ---------------------------------------------------------------- tablas
def make_table(headers, stretch_col=None):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.setAlternatingRowColors(True)
    t.setShowGrid(False)
    t.verticalHeader().setVisible(False)
    hh = t.horizontalHeader()
    hh.setHighlightSections(False)
    hh.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    if stretch_col is not None:
        hh.setSectionResizeMode(stretch_col, QHeaderView.ResizeMode.Stretch)
    return t


def fill_table(t, rows, ids=None, right=()):
    t.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            it = QTableWidgetItem(str(val))
            if c in right:
                it.setTextAlignment(ALIGN_R)
            if c == 0 and ids is not None:
                it.setData(Qt.ItemDataRole.UserRole, ids[r])
            t.setItem(r, c, it)


def selected_id(t):
    row = t.currentRow()
    if row < 0 or t.item(row, 0) is None:
        return None
    return t.item(row, 0).data(Qt.ItemDataRole.UserRole)


def export_table(parent, table, default_name):
    path, _ = QFileDialog.getSaveFileName(parent, "Exportar a CSV", default_name, "CSV (*.csv)")
    if not path:
        return
    headers = [table.horizontalHeaderItem(c).text() for c in range(table.columnCount())]
    rows = [[table.item(r, c).text() if table.item(r, c) else "" for c in range(table.columnCount())]
            for r in range(table.rowCount())]
    exporter.write_csv(path, headers, rows)
    notify(parent, f"Archivo guardado en {path}")


# ---------------------------------------------------------------- graficas
def nice_max(v):
    if v <= 0:
        return 1
    exp = 10 ** math.floor(math.log10(v))
    f = v / exp
    for m in (1, 2, 2.5, 5, 10):
        if f <= m:
            return m * exp
    return 10 * exp


def _small_font(p, size=9, bold=False):
    f = QFont(p.font())
    f.setPointSize(size)
    f.setBold(bold)
    p.setFont(f)


class _Chart(QWidget):
    """Base de las gráficas: se «dibujan» con una animación al mostrarse o al cambiar los datos."""

    def __init__(self):
        super().__init__()
        self._t = 1.0
        self._last = None
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(750)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_t)
        self.setMouseTracking(True)

    def _on_t(self, v):
        self._t = float(v)
        self.update()

    def animate(self):
        self._anim.stop()
        self._t = 0.0
        self._anim.start()

    def _changed(self, snapshot):
        """True si los datos son distintos a los últimos dibujados (así no se re-anima en cada refresco)."""
        if snapshot == self._last:
            return False
        self._last = snapshot
        return True

    def showEvent(self, e):
        super().showEvent(e)
        if self._last is not None:
            self.animate()

    def _painter(self):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        _small_font(p)
        return p

    def _empty(self, p, text):
        pal = theme.palette()
        p.setPen(QColor(pal["muted"]))
        p.drawText(QRectF(0, 0, self.width(), self.height()), I_C, text)


class BarChart(_Chart):
    """Barras agrupadas. series = [(nombre, valores, 'solid'|'outline')]"""

    def __init__(self, height=230):
        super().__init__()
        self.setMinimumHeight(height)
        self.labels, self.series = [], []

    def set_data(self, labels, series):
        snap = (tuple(labels), tuple((n, tuple(v), st) for n, v, st in series))
        self.labels, self.series = labels, series
        if self._changed(snap):
            self.animate()
        else:
            self.update()

    def mouseMoveEvent(self, e):
        if not self.labels:
            return
        left, right = 52, 10
        gw = (self.width() - left - right) / len(self.labels)
        gi = int((e.position().x() - left) // gw) if gw > 0 else -1
        if 0 <= gi < len(self.labels):
            lines = [str(self.labels[gi])] + [f"{n}: {money(v[gi])}" for n, v, _ in self.series]
            QToolTip.showText(e.globalPosition().toPoint(), "\n".join(lines), self)

    def paintEvent(self, _):
        p = self._painter()
        pal = theme.palette()
        if not self.labels or not any(v for s in self.series for v in s[1]):
            self._empty(p, "Aún no hay datos para mostrar")
            return
        left, right, top, bottom = 52, 10, 30, 26
        plot = QRectF(left, top, self.width() - left - right, self.height() - top - bottom)
        maxv = nice_max(max(v for s in self.series for v in s[1]))
        p.setPen(QPen(QColor(pal["grid"]), 1))
        for i in range(5):
            y = plot.bottom() - plot.height() * i / 4
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(QColor(pal["muted"]))
            p.drawText(QRectF(0, y - 9, left - 6, 18), I_R, compact(maxv * i / 4))
            p.setPen(QPen(QColor(pal["grid"]), 1))
        n, ns = len(self.labels), len(self.series)
        gw = plot.width() / n
        bw = min(34.0, gw * 0.75 / ns)
        for gi, lab in enumerate(self.labels):
            gx = plot.left() + gw * gi + gw / 2 - bw * ns / 2
            for si, (_, vals, style) in enumerate(self.series):
                h = plot.height() * vals[gi] / maxv * self._t
                r = QRectF(gx + si * bw, plot.bottom() - h, bw - 3, h)
                if style == "solid":
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(pal["chart"]))
                else:
                    p.setPen(QPen(QColor(pal["chart"]), 1.5))
                    p.setBrush(QColor(pal["chart_dim"]))
                p.drawRoundedRect(r, 3, 3)
            p.setPen(QColor(pal["muted"]))
            p.drawText(QRectF(plot.left() + gw * gi, plot.bottom() + 4, gw, 18), I_C, str(lab))
        # leyenda
        x = plot.left()
        for name, _, style in self.series:
            p.setPen(QPen(QColor(pal["chart"]), 1.5))
            p.setBrush(QColor(pal["chart"] if style == "solid" else pal["chart_dim"]))
            p.drawRoundedRect(QRectF(x, 8, 12, 12), 3, 3)
            p.setPen(QColor(pal["text"]))
            p.drawText(QRectF(x + 17, 4, 160, 20), I_L, name)
            x += 28 + len(name) * 7


class HBarChart(_Chart):
    """Barras horizontales. rows = [(nombre, valor, presupuesto|None)]"""
    ROW = 34

    def __init__(self):
        super().__init__()
        self.rows = []
        self.setMinimumHeight(120)

    def set_data(self, rows):
        snap = tuple((n, v, b) for n, v, b in rows)
        self.rows = rows
        self.setMinimumHeight(max(120, self.ROW * len(rows) + 10))
        if self._changed(snap):
            self.animate()
        else:
            self.update()

    def paintEvent(self, _):
        p = self._painter()
        pal = theme.palette()
        if not self.rows:
            self._empty(p, "Sin gastos en este periodo")
            return
        lw, vw = 130, 150
        bx, bwid = lw + 8, max(40, self.width() - lw - vw - 16)
        maxv = max(max(r[1], r[2] or 0) for r in self.rows) or 1
        for i, (name, val, budget) in enumerate(self.rows):
            y = i * self.ROW + 4
            p.setPen(QColor(pal["text"]))
            p.drawText(QRectF(0, y, lw, 24), I_L, p.fontMetrics().elidedText(name, Qt.TextElideMode.ElideRight, lw))
            p.setPen(QPen(QColor(pal["border"]), 1))
            p.setBrush(QColor(pal["chart_dim"]))
            p.drawRoundedRect(QRectF(bx, y + 5, bwid, 14), 4, 4)
            over = bool(budget) and val > budget
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(pal["chart"]))
            p.drawRoundedRect(QRectF(bx, y + 5, max(3.0, bwid * val / maxv * self._t), 14), 4, 4)
            if budget:
                mx = bx + bwid * budget / maxv
                p.setPen(QPen(QColor(pal["text"]), 2))
                p.drawLine(QPointF(mx, y + 1), QPointF(mx, y + 23))
            p.setPen(QColor(pal["text"]))
            txt = money(val) + (" ⚠" if over else "")
            p.drawText(QRectF(bx + bwid + 8, y, vw, 24), I_L, txt)


class LineChart(_Chart):
    def __init__(self, height=200):
        super().__init__()
        self.setMinimumHeight(height)
        self.labels, self.values = [], []

    def set_data(self, labels, values):
        snap = (tuple(labels), tuple(values))
        self.labels, self.values = labels, values
        if self._changed(snap):
            self.animate()
        else:
            self.update()

    def mouseMoveEvent(self, e):
        n = len(self.values)
        if n < 2:
            return
        left, right = 60, 14
        i = round((e.position().x() - left) / max(1, self.width() - left - right) * (n - 1))
        if 0 <= i < n:
            QToolTip.showText(e.globalPosition().toPoint(), f"{self.labels[i]}: {money(self.values[i])}", self)

    def paintEvent(self, _):
        p = self._painter()
        pal = theme.palette()
        if len(self.values) < 2:
            self._empty(p, "Se irá llenando conforme uses la app\n(se guarda una foto de tu patrimonio cada día)")
            return
        left, right, top, bottom = 60, 14, 14, 26
        plot = QRectF(left, top, self.width() - left - right, self.height() - top - bottom)
        lo, hi = min(self.values), max(self.values)
        if hi == lo:
            hi, lo = hi + 1, lo - 1
        pad = (hi - lo) * 0.1
        lo, hi = lo - pad, hi + pad
        p.setPen(QPen(QColor(pal["grid"]), 1))
        for i in range(4):
            y = plot.bottom() - plot.height() * i / 3
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(QColor(pal["muted"]))
            p.drawText(QRectF(0, y - 9, left - 6, 18), I_R, compact(lo + (hi - lo) * i / 3))
            p.setPen(QPen(QColor(pal["grid"]), 1))
        n = len(self.values)
        pts = [QPointF(plot.left() + plot.width() * i / (n - 1),
                       plot.bottom() - plot.height() * (v - lo) / (hi - lo)) for i, v in enumerate(self.values)]
        # la línea se va trazando de izquierda a derecha
        prog = self._t * (n - 1)
        full = min(int(prog), n - 1)
        shown = list(pts[:full + 1])
        if full < n - 1:
            frac = prog - full
            a, b = pts[full], pts[full + 1]
            shown.append(QPointF(a.x() + (b.x() - a.x()) * frac, a.y() + (b.y() - a.y()) * frac))
        if len(shown) >= 2:
            area = QPainterPath(QPointF(shown[0].x(), plot.bottom()))
            for pt in shown:
                area.lineTo(pt)
            area.lineTo(QPointF(shown[-1].x(), plot.bottom()))
            area.closeSubpath()
            grad = QLinearGradient(0, plot.top(), 0, plot.bottom())
            top_c, bot_c = QColor(pal["chart"]), QColor(pal["chart"])
            top_c.setAlpha(80)
            bot_c.setAlpha(0)
            grad.setColorAt(0, top_c)
            grad.setColorAt(1, bot_c)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(grad)
            p.drawPath(area)
        p.setPen(QPen(QColor(pal["chart"]), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        for a, b in zip(shown, shown[1:]):
            p.drawLine(a, b)
        p.setBrush(QColor(pal["chart"]))
        for pt in shown[:full + 1]:
            p.drawEllipse(pt, 3.5, 3.5)
        p.setPen(QColor(pal["muted"]))
        p.drawText(QRectF(plot.left() - 20, plot.bottom() + 5, 90, 18), I_L, self.labels[0])
        p.drawText(QRectF(plot.right() - 70, plot.bottom() + 5, 90, 18), I_R, self.labels[-1])


# ---------------------------------------------------------------- formularios
def spin_money(decimals, symbol, allow_negative=False, value=0.0):
    s = QDoubleSpinBox()
    s.setLocale(QLocale(QLocale.Language.Spanish, QLocale.Country.Colombia))
    s.setDecimals(decimals)
    s.setRange(-1e13 if allow_negative else 0, 1e13)
    s.setGroupSeparatorShown(True)
    s.setPrefix(f"{symbol} ")
    s.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
    s.setValue(float(value or 0))
    return s


class FormDialog(QDialog):
    """Formulario genérico a partir de una lista de campos.

    Campo = dict(key, label, type, [choices, required, positive, allow_negative, min, max, default])
    type: text | note | money | percent | int | date | date_opt | choice
    """

    def __init__(self, parent, title, fields, values=None, decimals=0, symbol="$"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(440)
        self.fields, self.widgets = fields, {}
        self.decimals, self.symbol = decimals, symbol
        values = values or {}
        lay = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)
        for f in fields:
            w = self._make(f, values.get(f["key"], f.get("default")))
            self.widgets[f["key"]] = w
            form.addRow(f["label"], w)
        lay.addLayout(form)
        self.error = label("", "muted", wrap=True)
        lay.addWidget(self.error)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        ok = box.button(QDialogButtonBox.StandardButton.Ok)
        ok.setText("Guardar")
        ok.setProperty("role", "primary")
        box.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def _make(self, f, val):
        t = f["type"]
        if t == "text":
            w = QLineEdit(str(val or ""))
        elif t == "note":
            w = QPlainTextEdit(str(val or ""))
            w.setFixedHeight(70)
        elif t == "money":
            w = spin_money(self.decimals, self.symbol, f.get("allow_negative", False), val or 0)
        elif t == "percent":
            w = QDoubleSpinBox()
            w.setDecimals(2)
            w.setRange(0, 1000)
            w.setSuffix(" %")
            w.setValue(float(val or 0))
        elif t == "int":
            w = QSpinBox()
            w.setRange(f.get("min", 0), f.get("max", 999999))
            if f.get("zero_text"):
                w.setSpecialValueText(f["zero_text"])
            w.setValue(int(val or 0))
        elif t in ("date", "date_opt"):
            w = QDateEdit()
            w.setCalendarPopup(True)
            w.setDisplayFormat("dd/MM/yyyy")
            if t == "date_opt":
                w.setMinimumDate(QDate(2000, 1, 1))
                w.setSpecialValueText("Sin fecha")
                w.setDate(QDate.fromString(val, "yyyy-MM-dd") if val else QDate(2000, 1, 1))
            else:
                w.setDate(QDate.fromString(val, "yyyy-MM-dd") if val else QDate.currentDate())
        elif t == "choice":
            w = QComboBox()
            for lab, data in f["choices"]:
                w.addItem(lab, data)
            idx = w.findData(val) if val is not None else 0
            w.setCurrentIndex(max(0, idx))
        else:
            raise ValueError(t)
        return w

    def _read(self, f):
        w, t = self.widgets[f["key"]], f["type"]
        if t == "text":
            return w.text().strip()
        if t == "note":
            return w.toPlainText().strip()
        if t in ("money", "percent"):
            return float(w.value())
        if t == "int":
            return int(w.value())
        if t == "date":
            return w.date().toString("yyyy-MM-dd")
        if t == "date_opt":
            return None if w.date() == w.minimumDate() else w.date().toString("yyyy-MM-dd")
        return w.currentData()

    def values(self):
        return {f["key"]: self._read(f) for f in self.fields}

    def accept(self):
        v = self.values()
        for f in self.fields:
            if f.get("required") and v[f["key"]] in ("", None):
                self.error.setText(f"⚠ Falta: {f['label']}")
                return
            if f.get("positive") and v[f["key"]] <= 0:
                self.error.setText(f"⚠ {f['label']} debe ser mayor que cero")
                return
        super().accept()

    @classmethod
    def ask(cls, parent, title, fields, values=None, decimals=0, symbol="$"):
        d = cls(parent, title, fields, values, decimals, symbol)
        return d.values() if d.exec() == QDialog.DialogCode.Accepted else None
