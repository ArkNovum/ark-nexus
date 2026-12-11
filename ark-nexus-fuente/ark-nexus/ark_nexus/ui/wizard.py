"""Asistente de primer inicio: bienvenida, configuración y tutorial. Con setup=False solo muestra el tutorial."""
import os
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QDialog, QFileDialog, QFrame, QHBoxLayout,
                               QLabel, QLineEdit, QProgressBar, QScrollArea, QVBoxLayout, QWidget)

from ..config import ASSETS_DIR
from ..core.fmt import MoneyFormat
from . import icons, theme
from .branding import PoweredBy
from .widgets import FadeStack, button, icon_label, label

TUTORIAL = [
    ("layers", "Perfiles: libros separados",
     "Un perfil es un libro contable independiente, por ejemplo «Personal» y «Mi empresa». "
     "Cada uno se guarda en su propio archivo. Cambia de perfil con el selector de arriba."),
    ("wallet", "Cuentas: dónde está tu dinero",
     "Crea tus cuentas (efectivo, banco, tarjeta…) en la sección «Cuentas». "
     "El saldo se calcula solo con tus movimientos; tú no tienes que sumar nada."),
    ("swap", "Movimientos: registra todo",
     "Usa «Ingreso» cuando entra dinero, «Gasto» cuando sale y «Transferencia» para pasar dinero entre "
     "tus cuentas. Elige una categoría para saber luego en qué se te va el dinero."),
    ("trend-up", "Activos y pasivos",
     "Activos es lo que tienes (vehículo, inmueble, equipos, inversiones). Pasivos es lo que debes "
     "(tarjetas, préstamos). Tu patrimonio neto = dinero en cuentas + activos − pasivos."),
    ("chart", "Inicio y Reportes",
     "Inicio te muestra el mes de un vistazo con gráficas. En Reportes comparas periodos "
     "(este mes contra el anterior, este año contra el pasado…) y ves el resumen anual."),
    ("target", "Mi plan",
     "Define presupuestos por categoría, revisa la regla 50/30/20, crea metas de ahorro y mira cuántos meses "
     "de gastos cubre tu colchón de emergencia."),
    ("sparkles", "Asistente de IA (local)",
     "Pregúntale cómo usar la app o cómo van tus números. Funciona con Ollama en tu propio computador: "
     "tus datos no salen a internet. Necesitas tener Ollama abierto y un modelo instalado (ver Ajustes)."),
    ("table", "Tus datos son tuyos",
     "Todo se guarda en una carpeta que tú eliges, junto con un reporte en Excel organizado por hojas "
     "(posición financiera, cuentas, activos, pasivos, movimientos…) listo para revisar o declarar. "
     "Puedes cambiar la carpeta y hacer respaldos con un clic. ¡Listo para empezar!"),
]


def _repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


def _section(icon_name, title):
    f = QFrame()
    f.setObjectName("card")
    v = QVBoxLayout(f)
    v.setContentsMargins(16, 14, 16, 14)
    v.setSpacing(10)
    head = QHBoxLayout()
    head.setSpacing(8)
    head.addWidget(icon_label(icon_name, 18))
    head.addWidget(label(title, "h2"))
    head.addStretch()
    v.addLayout(head)
    return f, v


class _Mock(QWidget):
    """Mini maqueta de la app en un tema (para elegir la apariencia con la vista previa a la vista)."""

    def __init__(self, pal):
        super().__init__()
        self.pal = pal
        self.setFixedSize(168, 92)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal, c = self.pal, QColor
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        clip = QPainterPath()
        clip.addRoundedRect(r, 9, 9)
        p.setClipPath(clip)
        p.fillRect(r, c(pal["bg"]))
        p.fillRect(QRectF(0, 0, 38, self.height()), c(pal["surface"]))
        for i in range(4):                                   # menú lateral
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c(pal["accent"] if i == 0 else pal["border"]))
            p.drawRoundedRect(QRectF(8, 12 + i * 14, 22, 6), 3, 3)
        for i in range(3):                                   # tarjetas
            p.setPen(QPen(c(pal["border"]), 1))
            p.setBrush(c(pal["surface"]))
            p.drawRoundedRect(QRectF(46 + i * 38, 10, 33, 20), 4, 4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c(pal["accent"]))
            p.drawRoundedRect(QRectF(50 + i * 38, 16, 16, 4), 2, 2)
        p.setPen(QPen(c(pal["accent"]), 2))                   # gráfica
        pts = [(48, 76), (72, 60), (94, 68), (118, 48), (140, 54), (158, 40)]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            p.drawLine(x1, y1, x2, y2)
        p.setClipping(False)
        p.setPen(QPen(c(pal["border"]), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, 9, 9)


class ThemeCard(QFrame):
    chosen = Signal(str)

    def __init__(self, name, title, pal):
        super().__init__()
        self.setObjectName("themecard")
        self.name = name
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 12, 12, 10)
        v.setSpacing(8)
        v.addWidget(_Mock(pal), 0, Qt.AlignmentFlag.AlignHCenter)
        t = label(title, "h2")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(t)
        self.setProperty("selected", False)

    def set_selected(self, on):
        self.setProperty("selected", bool(on))
        _repolish(self)

    def mousePressEvent(self, e):
        self.chosen.emit(self.name)
        super().mousePressEvent(e)


class Wizard(QDialog):
    def __init__(self, settings, setup=True, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Bienvenido a ARK NEXUS" if setup else "Tutorial de ARK NEXUS")
        self.setWindowIcon(QIcon(str(ASSETS_DIR / "icon.png")))
        self.setMinimumSize(900, 600)
        self.resize(960, 620)
        self.settings, self.setup = settings, setup
        self.result_values = None
        self._theme = settings.theme

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_side())

        right = QVBoxLayout()
        right.setContentsMargins(38, 26, 38, 22)
        right.setSpacing(10)
        top = QHBoxLayout()
        self.step_lbl = label("", "muted")
        top.addWidget(self.step_lbl)
        top.addStretch()
        self.skip = button("Omitir tutorial", "ghost", icon="")
        self.skip.clicked.connect(self._finish)
        top.addWidget(self.skip)
        right.addLayout(top)
        self.bar = QProgressBar()
        self.bar.setObjectName("wizprogress")
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        right.addWidget(self.bar)
        right.addSpacing(6)

        self.stack = FadeStack()
        if setup:
            self.stack.addWidget(self._welcome())
            self.stack.addWidget(self._config())
            self.stack.addWidget(self._report_info())
        for icon_name, title, text in TUTORIAL:
            self.stack.addWidget(self._tutorial_page(icon_name, title, text))
        right.addWidget(self.stack, 1)

        nav = QHBoxLayout()
        self.back = button("Atrás")
        self.next = button("Siguiente", "primary")
        self.next.setLayoutDirection(Qt.LayoutDirection.RightToLeft)     # icono a la derecha del texto
        self.next.setMinimumWidth(140)
        self.next.setDefault(True)
        self.back.clicked.connect(lambda: self.go(-1))
        self.next.clicked.connect(lambda: self.go(1))
        nav.addStretch()
        nav.addWidget(self.back)
        nav.addWidget(self.next)
        right.addLayout(nav)
        root.addLayout(right, 1)
        self._update(animated=False)

    # ---------- panel izquierdo ----------
    def _build_side(self):
        side = QFrame()
        side.setObjectName("brandpanel")
        side.setFixedWidth(272)
        v = QVBoxLayout(side)
        v.setContentsMargins(26, 30, 26, 20)
        v.setSpacing(4)
        logo = QLabel()
        pm = QPixmap(str(ASSETS_DIR / "icon.png"))
        if not pm.isNull():
            logo.setPixmap(pm.scaled(88, 88, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        logo.setAlignment(Qt.AlignmentFlag.AlignLeft)
        v.addWidget(logo)
        v.addSpacing(8)
        v.addWidget(label("ARK NEXUS", "title"))
        v.addWidget(label("Tu contabilidad, privada\ny en tu computador.", "muted"))
        v.addSpacing(26)

        if self.setup:
            n_tut = len(TUTORIAL)
            groups = [("Bienvenida", [0]), ("Configuración", [1]), ("Datos del reporte", [2]),
                      ("Cómo se usa", list(range(3, 3 + n_tut)))]
        else:
            groups = [(t, [i]) for i, (_, t, _) in enumerate(TUTORIAL)]
        self.steps = []
        for title, pages in groups:
            row = QHBoxLayout()
            row.setSpacing(8)
            ic = icon_label("dot", 16, "muted")
            tx = label(title, "step")
            row.addWidget(ic)
            row.addWidget(tx, 1)
            v.addLayout(row)
            v.addSpacing(8)
            self.steps.append((ic, tx, pages))
        v.addStretch()
        v.addWidget(PoweredBy(image_width=104, show_text=False))
        return side

    def _refresh_steps(self):
        cur = self.stack.currentIndex()
        for ic, tx, pages in self.steps:
            if cur in pages:
                name, color, role = "chevron-right", "accent", "step_on"
            elif max(pages) < cur:
                name, color, role = "check", "accent", "step"
            else:
                name, color, role = "dot", "muted", "step"
            ic.setProperty("iconName", name)
            ic.setProperty("iconColor", color)
            icons.apply_to_label(ic)
            if tx.property("role") != role:
                tx.setProperty("role", role)
                _repolish(tx)

    # ---------- páginas ----------
    def _welcome(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addStretch()
        pm = QPixmap(str(ASSETS_DIR / "icon.png"))
        big = QLabel()
        if not pm.isNull():
            big.setPixmap(pm.scaled(120, 120, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        big.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(big)
        v.addSpacing(6)
        t = label("Bienvenido a ARK NEXUS", "title")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(t)
        d = label("Tu contabilidad personal y de negocio, hecha para que sea clara y sencilla.\n"
                  "Vamos a configurarla en un minuto y luego te muestro cómo se usa.", "muted", wrap=True)
        d.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(d)
        v.addSpacing(10)
        chips = QHBoxLayout()
        chips.setSpacing(8)
        chips.addStretch()
        for text in ("100% local", "Sin suscripciones", "IA opcional", "Reporte en Excel"):
            chips.addWidget(label(text, "chip"))
        chips.addStretch()
        v.addLayout(chips)
        v.addStretch()
        return w

    def _config(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        scroll.setWidget(inner)
        v = QVBoxLayout(inner)
        v.setContentsMargins(0, 0, 10, 0)
        v.setSpacing(12)
        v.addWidget(label("Configuración inicial", "title"))
        v.addWidget(label("Puedes cambiar todo esto después en Ajustes.", "muted"))

        # --- carpeta
        f, fv = _section("folder", "¿Dónde guardamos tus datos?")
        row = QHBoxLayout()
        self.folder = QLineEdit(self.settings.data_dir)
        browse = button("Examinar…")
        browse.clicked.connect(self._browse)
        row.addWidget(self.folder, 1)
        row.addWidget(browse)
        fv.addLayout(row)
        self.folder_msg = label("", "muted", wrap=True)
        fv.addWidget(self.folder_msg)
        self.folder.textChanged.connect(self._check_folder)
        v.addWidget(f)

        # --- perfil + moneda
        two = QHBoxLayout()
        two.setSpacing(12)
        f, pv = _section("user", "Tu primer perfil")
        self.pname = QLineEdit("Personal")
        self.pname.setPlaceholderText("Ej. Personal, Mi empresa…")
        pv.addWidget(self.pname)
        self.seed = QCheckBox("Crear cuentas y categorías sugeridas")
        self.seed.setChecked(True)
        pv.addWidget(self.seed)
        pv.addStretch()
        two.addWidget(f, 1)

        f, mv = _section("coin", "Moneda")
        self.sym_group, self.dec_group = QButtonGroup(self), QButtonGroup(self)
        srow = QHBoxLayout()
        srow.setSpacing(6)
        for i, s in enumerate(("$", "US$", "€")):
            b = button(s, "chip", icon="")
            b.setCheckable(True)
            b.setChecked(i == 0)
            self.sym_group.addButton(b, i)
            srow.addWidget(b)
        self.custom_sym = QLineEdit()
        self.custom_sym.setPlaceholderText("Otro")
        self.custom_sym.setMaxLength(5)
        self.custom_sym.setFixedWidth(70)
        srow.addWidget(self.custom_sym)
        srow.addStretch()
        mv.addLayout(srow)
        drow = QHBoxLayout()
        drow.setSpacing(6)
        for val, text in ((0, "Sin decimales"), (2, "2 decimales")):
            b = button(text, "chip", icon="")
            b.setCheckable(True)
            b.setChecked(val == 0)
            self.dec_group.addButton(b, val)
            drow.addWidget(b)
        drow.addStretch()
        mv.addLayout(drow)
        self.preview = label("", "muted")
        mv.addWidget(self.preview)
        two.addWidget(f, 1)
        v.addLayout(two)
        self.sym_group.idClicked.connect(lambda _: (self.custom_sym.clear(), self._preview()))
        self.dec_group.idClicked.connect(lambda _: self._preview())
        self.custom_sym.textChanged.connect(lambda _: self._preview())

        # --- apariencia + excel
        two = QHBoxLayout()
        two.setSpacing(12)
        f, av = _section("palette", "Apariencia")
        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.theme_cards = {}
        for name, title, pal in (("dark", "Oscuro · negro y dorado", theme.DARK), ("light", "Claro · blanco y dorado", theme.LIGHT)):
            c = ThemeCard(name, title, pal)
            c.chosen.connect(self._pick_theme)
            self.theme_cards[name] = c
            cards.addWidget(c)
        av.addLayout(cards)
        two.addWidget(f, 3)

        f, xv = _section("table", "Reporte en Excel")
        self.auto_excel = QCheckBox("Guardar un reporte en Excel junto a mis datos")
        self.auto_excel.setChecked(bool(self.settings.auto_excel))
        xv.addWidget(self.auto_excel)
        xv.addWidget(label("Se actualiza solo en la carpeta «Reportes», organizado por hojas: posición financiera, "
                           "cuentas, activos, pasivos, ingresos, gastos y movimientos.", "muted", wrap=True))
        xv.addStretch()
        two.addWidget(f, 2)
        v.addLayout(two)

        self.err = label("", "warn", wrap=True)
        v.addWidget(self.err)
        v.addStretch()
        self._pick_theme(self._theme, live=False)
        self._check_folder()
        self._preview()
        return scroll

    def _tutorial_page(self, icon_name, title, text):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addStretch()
        badge = QFrame()
        badge.setObjectName("iconbadge")
        badge.setFixedSize(56, 56)
        bl = QVBoxLayout(badge)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(icon_label(icon_name, 28), 0, Qt.AlignmentFlag.AlignCenter)
        v.addWidget(badge)
        v.addSpacing(10)
        v.addWidget(label(title, "title"))
        body = label(text, None, wrap=True)
        f = body.font()
        if f.pointSizeF() > 0:
            f.setPointSizeF(f.pointSizeF() + 1.5)
            body.setFont(f)
        body.setMaximumWidth(560)
        v.addWidget(body)
        v.addStretch()
        return w

    def _report_info(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        scroll.setWidget(inner)
        v = QVBoxLayout(inner)
        v.setContentsMargins(0, 0, 10, 0)
        v.setSpacing(12)
        v.addWidget(label("Datos para el reporte", "title"))
        v.addWidget(label("Opcional. Puedes omitirlos ahora y completarlos luego en Ajustes. "
                          "Se guardan en este perfil y aparecen en la hoja Control contable del Excel.",
                          "muted", wrap=True))
        f, form = _section("user", "Identificación y contexto contable")
        self.report_fields = {}
        specs = [
            ("legal_name", "Nombre o razón social", "Ej. nombre completo o empresa"),
            ("id_number", "NIT / documento", "Opcional"),
            ("taxpayer_type", "Tipo de contribuyente", "Persona natural o jurídica"),
            ("tax_responsibility", "Responsabilidad / obligación", "Si la conoces"),
            ("municipality", "Domicilio / municipio", "Municipio y departamento"),
            ("ciiu", "Actividad económica / CIIU", "Código o descripción"),
            ("accounting_group", "Marco y grupo contable", "Si aplica o lo conoces"),
            ("report_target", "Formulario o reporte DIAN objetivo", "Si aplica o lo conoces"),
        ]
        for key, title, hint in specs:
            edit = QLineEdit()
            edit.setPlaceholderText(hint)
            self.report_fields[key] = edit
            form.addWidget(label(title, "muted"))
            form.addWidget(edit)
        v.addWidget(f)
        v.addWidget(label("Privacidad: estos datos se guardan solo en tu perfil local. No se envían al asistente de IA "
                          "ni a la DIAN. El contador público completa su identificación y firma después de revisar el reporte.",
                          "muted", wrap=True))
        v.addStretch()
        return scroll

    # ---------- configuración: ayudas ----------
    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Elige la carpeta de datos", self.folder.text() or str(Path.home()))
        if d:
            self.folder.setText(d)

    def _folder_state(self):
        """(ok, mensaje) sobre la carpeta elegida."""
        text = self.folder.text().strip()
        if not text:
            return False, "Escribe o elige una carpeta."
        p = Path(text).expanduser()
        a = p
        while not a.exists() and a != a.parent:
            a = a.parent
        if not a.is_dir() or not os.access(a, os.W_OK):
            return False, "No tengo permiso para guardar ahí. Elige otra carpeta."
        if p.exists():
            return True, f"Listo: tus datos y reportes quedarán en {p}"
        return True, f"La carpeta no existe todavía: la crearé en {p}"

    def _check_folder(self, *_):
        ok, msg = self._folder_state()
        self.folder_msg.setText(("✓  " if ok else "⚠  ") + msg)
        self.folder_msg.setProperty("role", "ok" if ok else "warn")
        _repolish(self.folder_msg)

    def _symbol(self):
        custom = self.custom_sym.text().strip()
        if custom:
            return custom
        b = self.sym_group.checkedButton()
        return b.text() if b else "$"

    def _decimals(self):
        return max(0, self.dec_group.checkedId())

    def _preview(self):
        self.preview.setText("Así se verá:  " + MoneyFormat(self._symbol(), self._decimals())(1234567.5))

    def _pick_theme(self, name, live=True):
        self._theme = name
        for k, c in self.theme_cards.items():
            c.set_selected(k == name)
        if live:                                  # vista previa inmediata de toda la ventana
            theme.apply(QApplication.instance(), name)
            icons.refresh_all(self)
            self._refresh_steps()

    # ---------- navegación ----------
    def _validate(self):
        if not self._folder_state()[0]:
            self.err.setText("⚠ Elige una carpeta donde pueda guardar.")
            return False
        if not self.pname.text().strip():
            self.err.setText("⚠ Escribe un nombre para tu primer perfil.")
            self.pname.setFocus()
            return False
        self.err.setText("")
        return True

    def _update(self, animated=True):
        i, n = self.stack.currentIndex(), self.stack.count()
        self.step_lbl.setText(f"Paso {i + 1} de {n}")
        self.back.setEnabled(i > 0)
        last = i == n - 1
        self.next.setText("Empezar" if last else "Siguiente")
        self.next.setProperty("iconName", "rocket" if last else "chevron-right")
        icons.apply_to_button(self.next)
        self.skip.setVisible(self.setup and 3 <= i < n - 1)
        target = round((i + 1) / n * 1000)
        if animated:
            a = QPropertyAnimation(self.bar, b"value", self)
            a.setDuration(380)
            a.setStartValue(self.bar.value())
            a.setEndValue(target)
            a.setEasingCurve(QEasingCurve.Type.OutCubic)
            a.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        else:
            self.bar.setValue(target)
        self._refresh_steps()

    def go(self, delta):
        i, n = self.stack.currentIndex(), self.stack.count()
        if delta > 0 and self.setup and i == 1 and not self._validate():
            return
        if delta > 0 and self.setup and i == 2:
            self.stack.setCurrentIndex(min(n - 1, i + delta))
            self._update()
            return
        if delta > 0 and i == n - 1:
            self._finish()
            return
        self.stack.setCurrentIndex(max(0, min(n - 1, i + delta)))
        self._update()

    def _finish(self):
        if self.setup:
            self.result_values = dict(
                data_dir=self.folder.text().strip(), name=self.pname.text().strip(),
                symbol=self._symbol(), decimals=self._decimals(), theme=self._theme,
                seed=self.seed.isChecked(), auto_excel=self.auto_excel.isChecked(),
                report_info={key: edit.text().strip() for key, edit in self.report_fields.items()})
        self.accept()
