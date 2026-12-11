import traceback
import random
from datetime import date
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QEvent, QSize, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QFont, QIcon, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel,
                               QMainWindow, QSizePolicy, QVBoxLayout, QWidget)

from .. import APP_NAME
from ..config import ASSETS_DIR, log_error
from ..core import excel_report, profiles, reports as R
from ..core.fmt import money
from . import icons
from .pages.ajustes import AjustesPage
from .pages.asistente import AsistentePage
from .pages.cuentas import CuentasPage
from .pages.dashboard import DashboardPage
from .pages.movimientos import MovimientosPage
from .pages.patrimonio import make_assets_page, make_liabilities_page
from .pages.plan import PlanPage
from .pages.reportes import ReportesPage
from .plugins import load_plugins
from .widgets import FadeStack, button, icon_label, info, label, notify
from .wizard import Wizard

SIDE_OPEN, SIDE_CLOSED = 236, 64      # ancho de la barra lateral expandida / contraída (solo iconos)
PAD = "     "                          # espacio antes del nombre: así, al contraer, no se asoma ninguna letra
EXCEL_DELAY_MS = 8000       # el reporte Excel se actualiza solo ~8 s después del último cambio


class MainWindow(QMainWindow):
    def __init__(self, state):
        super().__init__()
        self.state = state
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(ASSETS_DIR / "icon.png")))
        self.resize(1200, 800)
        self.setMinimumSize(980, 620)

        root = QWidget()
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        # ---------- barra lateral ----------
        # La barra «flota» sobre el contenido (no está dentro del layout): al abrirse con el mouse no
        # reacomoda las pantallas, y por eso la animación es fluida. `rail` reserva su espacio.
        self._root = root
        self._rail = QWidget()
        side = QFrame(root)
        side.setObjectName("sidebar")
        self.side = side
        side.move(0, 0)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(0, 24, 0, 28)      # márgenes mayores: respetan las esquinas redondeadas
        sv.setSpacing(2)
        logo = QLabel()
        self.logo = logo
        pm = QPixmap(str(ASSETS_DIR / "icon.png"))
        self._logo_pm = None if pm.isNull() else pm
        if not pm.isNull():
            logo.setPixmap(pm.scaled(60, 60, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sv.addWidget(logo)
        name = label(APP_NAME, "title")
        self.app_name = name
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nf = QFont(name.font())
        nf.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2)
        name.setFont(nf)
        name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._name_fx = QGraphicsOpacityEffect(name)          # el nombre se desvanece al contraer
        name.setGraphicsEffect(self._name_fx)
        sv.addWidget(name)
        sv.addSpacing(14)

        self.stack = FadeStack()
        self.pages = {}
        entries = [
            ("dashboard", "Inicio", "home", DashboardPage(state)),
            ("movimientos", "Movimientos", "swap", MovimientosPage(state)),
            ("cuentas", "Cuentas", "wallet", CuentasPage(state)),
            ("activos", "Activos", "trend-up", make_assets_page(state)),
            ("pasivos", "Pasivos", "trend-down", make_liabilities_page(state)),
            ("plan", "Mi plan", "target", PlanPage(state)),
            ("reportes", "Reportes", "chart", ReportesPage(state)),
            ("asistente", "Asistente IA", "sparkles", AsistentePage(state)),
        ]
        for pname, _glyph, page in load_plugins(state):
            entries.append((f"plugin_{pname}", pname, "layers", page))
        entries.append(("ajustes", "Ajustes", "sliders", AjustesPage(state, self.show_tutorial)))

        self._nav = []                      # (botón, texto) para poder contraer/expandir la barra
        self._side_anim = None
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for i, (key, text, icon_name, page) in enumerate(entries):
            btn = button(PAD + text, "nav", icon=icon_name)
            btn.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
            btn.setCheckable(True)
            btn.setToolTip(text)
            self._nav.append((btn, text))
            btn.setMinimumHeight(40)
            btn.setProperty("iconPx", 20)
            btn.setIconSize(QSize(20, 20))
            icons.apply_to_button(btn)
            btn.clicked.connect(lambda _=False, idx=i: self.stack.setCurrentIndex(idx))
            self.group.addButton(btn, i)
            sv.addWidget(btn)
            self.stack.addWidget(page)
            self.pages[key] = page
        self.group.button(0).setChecked(True)
        sv.addStretch()

        h.addWidget(self._rail)

        # ---------- zona principal ----------
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        top = QFrame()
        top.setObjectName("topbar")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(24, 10, 20, 10)
        tl.setSpacing(6)
        tl.addWidget(icon_label("user", 18, "muted"))
        tl.addWidget(label("Perfil:", "muted"))
        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumWidth(210)
        self.profile_combo.activated.connect(self._profile_picked)
        tl.addWidget(self.profile_combo)
        tl.addStretch()
        self.excel_btn = button("Reporte Excel", "ghost", "Guardar ahora el reporte en Excel (hojas por secciones)", icon="table")
        self.excel_btn.clicked.connect(self.export_excel_now)
        self.theme_btn = button("", "ghost", "Cambiar entre modo oscuro y claro", icon="sun")
        self.theme_btn.clicked.connect(self.toggle_theme)
        help_btn = button("Tutorial", "ghost", icon="help")
        help_btn.clicked.connect(self.show_tutorial)
        for w in (self.excel_btn, self.theme_btn, help_btn):
            tl.addWidget(w)
        right.addWidget(top)
        self.plan_offer = QFrame()
        self.plan_offer.setObjectName("planoffer")
        offer_row = QHBoxLayout(self.plan_offer)
        offer_row.setContentsMargins(16, 10, 12, 10)
        offer_copy = QVBoxLayout()
        offer_copy.setSpacing(2)
        offer_copy.addWidget(label("¿Te gustaría revisar un plan de cuatro semanas?", "h2"))
        offer_copy.addWidget(label("Es opcional, requiere Ollama y solo se prepara si lo eliges.",
                                   "muted", wrap=True))
        offer_row.addLayout(offer_copy, 1)
        offer_open = button("Crear plan", "primary")
        offer_open.clicked.connect(self._open_plan_from_offer)
        offer_later = button("Ahora no")
        offer_later.clicked.connect(self.plan_offer.hide)
        offer_disable = button("No mostrar")
        offer_disable.clicked.connect(self._disable_plan_offer)
        offer_row.addWidget(offer_open)
        offer_row.addWidget(offer_later)
        offer_row.addWidget(offer_disable)
        self.plan_offer.hide()
        right.addWidget(self.plan_offer)

        # recordatorio de pagos de pasivos (según el día de pago de cada uno)
        self.due_banner = QFrame()
        self.due_banner.setObjectName("planoffer")
        due_row = QHBoxLayout(self.due_banner)
        due_row.setContentsMargins(16, 10, 12, 10)
        due_copy = QVBoxLayout()
        due_copy.setSpacing(2)
        self.due_title = label("", "h2")
        self.due_detail = label("", "muted", wrap=True)
        due_copy.addWidget(self.due_title)
        due_copy.addWidget(self.due_detail)
        due_row.addLayout(due_copy, 1)
        due_open = button("Ver pasivos", "primary")
        due_open.clicked.connect(lambda: self.stack.setCurrentWidget(self.pages["pasivos"]))
        due_close = button("Entendido")
        due_close.clicked.connect(self._dismiss_due_banner)
        due_row.addWidget(due_open)
        due_row.addWidget(due_close)
        self.due_banner.hide()
        self._due_dismissed = None          # (perfil, día) en que se cerró el aviso
        right.addWidget(self.due_banner)
        right.addWidget(self.stack, 1)
        h.addLayout(right, 1)

        # reporte Excel automático (con un pequeño retraso para no escribir en cada clic)
        self._excel_timer = QTimer(self)
        self._excel_timer.setSingleShot(True)
        self._excel_timer.setInterval(EXCEL_DELAY_MS)
        self._excel_timer.timeout.connect(self._auto_excel)
        self._plan_offer_timer = QTimer(self)
        self._plan_offer_timer.setSingleShot(True)
        self._plan_offer_timer.timeout.connect(self._show_plan_offer)
        self._backup_dirty = False

        state.profile_changed.connect(self.reload_profiles)
        state.theme_changed.connect(self._theme_changed)
        state.data_changed.connect(self.refresh_current)
        state.data_changed.connect(self._data_was_changed)
        state.data_changed.connect(self._update_due_banner)
        state.plan_offer_changed.connect(self._plan_offer_setting_changed)
        self.stack.currentChanged.connect(lambda _: self.refresh_current())
        self._theme_label()
        self.reload_profiles()
        self.refresh_current()
        self._collapsed = True              # la barra siempre queda con iconos y se abre sola con el mouse
        self._hover_open = False
        self._logo_px = 0
        self._sync_sidebar(animate=False)
        self.side.raise_()                          # por encima del contenido
        self.side.installEventFilter(self)          # abrir/cerrar la barra con el mouse
        root.installEventFilter(self)               # mantener la barra a la altura de la ventana
        self._schedule_plan_offer()

    def _update_due_banner(self):
        """Muestra el aviso si algún pasivo vence hoy o en los próximos 3 días (o ya es el día de pago)."""
        b = self.state.book
        if not b:
            self.due_banner.hide()
            return
        key = (b.path.name, date.today().isoformat())
        due = R.liability_reminders(b, date.today(), within_days=3)
        if not due or self._due_dismissed == key:
            self.due_banner.hide()
            return
        n = len(due)
        self.due_title.setText("Tienes un pago de pasivo próximo" if n == 1 else f"Tienes {n} pagos de pasivos próximos")
        parts = []
        for d in due[:4]:
            when = "hoy" if d["days"] == 0 else "mañana" if d["days"] == 1 else f"en {d['days']} días"
            acc = f" desde {d['account']}" if d["account"] else " (sin cuenta de pago definida)"
            parts.append(f"{d['name']} {when}{acc}: {money(d['amount'])}")
        if n > 4:
            parts.append(f"y {n - 4} más")
        self.due_detail.setText(" · ".join(parts))
        self.due_banner.show()

    def _dismiss_due_banner(self):
        b = self.state.book
        if b:
            self._due_dismissed = (b.path.name, date.today().isoformat())
        self.due_banner.hide()

    def _schedule_plan_offer(self):
        if not self.state.settings.offer_personal_plan or self.plan_offer.isVisible():
            return
        last = self.state.settings.plan_offer_last_shown
        try:
            if last and (date.today() - date.fromisoformat(last)).days < 30:
                return
        except ValueError:
            pass
        if not self._plan_offer_timer.isActive():
            self._plan_offer_timer.start(random.randint(25_000, 90_000))

    def _show_plan_offer(self):
        if not self.state.settings.offer_personal_plan:
            return
        if not self.isVisible() or self.isMinimized():
            self._plan_offer_timer.start(random.randint(20_000, 45_000))
            return
        self.state.settings.plan_offer_last_shown = date.today().isoformat()
        self.state.settings.save()
        self.plan_offer.show()

    def _open_plan_from_offer(self):
        self.plan_offer.hide()
        self.stack.setCurrentWidget(self.pages["plan"])
        self.pages["plan"].generate_ai_plan()

    def _disable_plan_offer(self):
        self.state.settings.offer_personal_plan = False
        self.state.settings.save()
        self._plan_offer_timer.stop()
        self.plan_offer.hide()

    def _plan_offer_setting_changed(self, enabled):
        if enabled:
            self._schedule_plan_offer()
        else:
            self._plan_offer_timer.stop()
            self.plan_offer.hide()

    # ---------- barra lateral contraíble ----------
    def eventFilter(self, obj, ev):
        if obj is self._root and ev.type() == QEvent.Type.Resize:
            self.side.setFixedHeight(self._root.height())
        elif obj is self.side and self._collapsed:
            if ev.type() == QEvent.Type.Enter:
                QTimer.singleShot(110, self._hover_enter)      # pequeña espera: evita aperturas accidentales
            elif ev.type() == QEvent.Type.Leave:
                QTimer.singleShot(260, self._hover_leave)
        return False

    def _hover_enter(self):
        if self._collapsed and not self._hover_open and self.side.underMouse():
            self._hover_open = True
            self._sync_sidebar(animate=True)

    def _hover_leave(self):
        if self._collapsed and self._hover_open and not self.side.underMouse():
            self._hover_open = False
            self._sync_sidebar(animate=True)

    def _set_side_width(self, w, rail=None):
        """Un fotograma de la animación: ancho de la barra, del espacio reservado, logo y nombre."""
        w = int(round(w))
        self.side.setFixedSize(w, self._root.height())
        if rail is not None and int(round(rail)) != self._rail.width():
            self._rail.setFixedWidth(int(round(rail)))
        p = max(0.0, min(1.0, (w - SIDE_CLOSED) / (SIDE_OPEN - SIDE_CLOSED)))
        self._name_fx.setOpacity(p * p)                     # el nombre aparece al final de la apertura
        self.app_name.setVisible(p > 0.02)
        if self._logo_pm is not None:                       # el logo crece/encoge de forma continua
            px = int(round(38 + 22 * p))
            if px != self._logo_px:
                self._logo_px = px
                self.logo.setPixmap(self._logo_pm.scaled(px, px, Qt.AspectRatioMode.KeepAspectRatio,
                                                         Qt.TransformationMode.SmoothTransformation))

    def _sync_sidebar(self, animate=True):
        """Lleva la barra al estado que toca: contraída (iconos) o abierta temporalmente por el mouse."""
        open_ = (not self._collapsed) or self._hover_open
        target = SIDE_OPEN if open_ else SIDE_CLOSED
        rail_target = SIDE_CLOSED                                        # la barra abierta por mouse NO empuja nada
        start_w, start_r = self.side.width(), self._rail.width()

        def texts():
            for b, t in self._nav:
                b.setText("" if not open_ else PAD + t)

        if self._side_anim is not None:
            self._side_anim.stop()
        if open_:
            texts()                       # al abrir, los nombres se van revelando conforme se ensancha la barra
        if not animate or (start_w == target and start_r == rail_target):
            self._set_side_width(target, rail_target)
            texts()
            return
        anim = QVariantAnimation(self)
        anim.setDuration(280 if open_ else 220)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.valueChanged.connect(lambda t: self._set_side_width(start_w + (target - start_w) * float(t),
                                                                 start_r + (rail_target - start_r) * float(t)))

        def done():
            self._set_side_width(target, rail_target)
            texts()                       # al contraer, los nombres se quitan al terminar

        anim.finished.connect(done)
        self._side_anim = anim
        anim.start()

    # ---------- helpers ----------
    def refresh_current(self, *_):
        page = self.stack.currentWidget()
        if self.state.book and hasattr(page, "refresh"):
            page.refresh()
        if self.state.book:
            self.statusBar().showMessage(f"Perfil «{self.state.book.name}» · guardado automático en {self.state.book.path}")

    def reload_profiles(self):
        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        cur = self.state.book.path if self.state.book else None
        for name, path in profiles.list_profiles(self.state.settings.data_dir):
            self.profile_combo.addItem(name, str(path))
            if cur and Path(path) == cur:
                self.profile_combo.setCurrentIndex(self.profile_combo.count() - 1)
        self.profile_combo.blockSignals(False)

    def _profile_picked(self, _):
        path = self.profile_combo.currentData()
        if path and (not self.state.book or Path(path) != self.state.book.path):
            self.state.open_profile(path)

    def toggle_theme(self):
        self.state.set_theme("light" if self.state.settings.theme == "dark" else "dark")

    def _theme_label(self):
        dark = self.state.settings.theme == "dark"
        self.theme_btn.setText("Modo claro" if dark else "Modo oscuro")
        self.theme_btn.setProperty("iconName", "sun" if dark else "moon")
        icons.apply_to_button(self.theme_btn)

    def _theme_changed(self):
        self._theme_label()
        icons.refresh_all(self)

    def show_tutorial(self):
        Wizard(self.state.settings, setup=False, parent=self).exec()
        icons.refresh_all(self)

    # ---------- reporte Excel ----------
    def reports_dir(self):
        return Path(self.state.settings.data_dir) / "Reportes"

    def export_excel_now(self):
        if not self.state.book:
            return
        try:
            out = excel_report.export_excel(self.state.book, self.reports_dir())
        except Exception as e:  # noqa: BLE001
            log_error(traceback.format_exc())
            return info(self, "No se pudo crear el reporte", str(e))
        notify(self, f"Reporte Excel guardado en {out}")

    def _schedule_excel(self):
        if self.state.settings.auto_excel and self.state.book:
            self._excel_timer.start()

    def _auto_excel(self):
        if self.state.settings.auto_excel and self.state.book:
            excel_report.auto_export(self.state.book, self.state.settings.data_dir)

    def _data_was_changed(self):
        self._backup_dirty = True
        self._schedule_excel()

    def closeEvent(self, e):
        self._excel_timer.stop()
        self._plan_offer_timer.stop()
        asistente = self.pages.get("asistente")
        if asistente:
            asistente.shutdown()
        plan = self.pages.get("plan")
        if plan:
            plan.shutdown()
        if self.state.book:
            if self.state.settings.auto_excel:
                excel_report.auto_export(self.state.book, self.state.settings.data_dir)
            if self.state.settings.auto_backup and self._backup_dirty:
                try:
                    profiles.auto_backup_profile(self.state.book.path,
                        Path(self.state.settings.data_dir) / "Respaldos", keep=10)
                except Exception:
                    log_error(traceback.format_exc())
            self.state.book.close()
        super().closeEvent(e)

