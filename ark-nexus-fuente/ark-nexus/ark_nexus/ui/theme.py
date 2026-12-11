"""Tema de dos colores: negro + dorado (oscuro) y blanco + dorado (claro)."""
from string import Template

from PySide6.QtGui import QColor, QPalette

DARK = dict(
    name="dark", bg="#0A0A0A", surface="#141414", surface2="#1E1B12", border="#3B3213",
    text="#F2E2A5", muted="#A88D3A", accent="#D4AF37", accent_hover="#E6C458",
    on_accent="#0A0A0A", chart="#D4AF37", chart_dim="#4A3C12", grid="#2A2410")
LIGHT = dict(
    name="light", bg="#FFFFFF", surface="#FFFDF6", surface2="#F7F0D8", border="#E4D6A2",
    text="#5C4506", muted="#8F7421", accent="#9C780A", accent_hover="#B38C14",
    on_accent="#FFFFFF", chart="#C9A227", chart_dim="#EADFB5", grid="#EFE6C4")

_current = {"p": DARK}


def palette():
    return _current["p"]


def is_dark():
    return _current["p"]["name"] == "dark"


QSS = Template("""
QWidget { color: $text; font-size: 13px; }
QMainWindow, QDialog { background: $bg; }
QLabel, QCheckBox, QRadioButton { background: transparent; }
QLabel[role="title"] { font-size: 24px; font-weight: 700; color: $accent; }
QLabel[role="h2"] { font-size: 15px; font-weight: 600; }
QLabel[role="muted"] { color: $muted; }
QLabel[role="kpi"] { font-size: 26px; font-weight: 700; color: $accent; }
QLabel[role="kicker"] { color: $muted; font-size: 9px; font-weight: 700; }
QLabel[role="brand"] { color: $accent; font-size: 12px; font-weight: 800; }
QLabel[role="chip"] { background: $surface2; border: 1px solid $border; border-radius: 11px; padding: 3px 11px; color: $muted; }
QLabel[role="ok"] { color: $accent; }
QLabel[role="warn"] { color: #E0654F; }
QLabel[role="step"] { color: $muted; font-size: 13px; }
QLabel[role="step_on"] { color: $accent; font-size: 13px; font-weight: 700; }
QFrame#card { background: $surface; border: 1px solid $border; border-radius: 14px; }
QFrame#card:hover { border-color: $muted; }
QFrame#sidebar { background: $surface; border: 1px solid $border; border-top-left-radius: 0px; border-bottom-left-radius: 0px;
  border-top-right-radius: 28px; border-bottom-right-radius: 28px; }
QFrame#topbar { background: transparent; border-bottom: 1px solid $border; }
QFrame#brandpanel { background: $surface; border-right: 1px solid $border; }
QFrame#hair { background: $border; border: none; min-height: 1px; max-height: 1px; }
QFrame#themecard { background: $surface; border: 2px solid $border; border-radius: 14px; }
QFrame#themecard:hover { border-color: $muted; }
QFrame#themecard[selected="true"] { border-color: $accent; background: $surface2; }
QFrame#toast { background: $surface2; border: 1px solid $accent; border-radius: 12px; }
QFrame#planoffer { background: $surface2; border: 1px solid $accent; border-radius: 12px; }
QFrame#iconbadge { background: $surface2; border: 1px solid $border; border-radius: 28px; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QPushButton { background: $surface2; border: 1px solid $border; border-radius: 9px; padding: 7px 14px; }
QPushButton:hover { border-color: $accent; }
QPushButton:focus { border: 2px solid $accent; }
QPushButton:pressed { background: $border; }
QPushButton:disabled { color: $muted; }
QPushButton[role="primary"] { background: $accent; color: $on_accent; border: 1px solid $accent; font-weight: 600; }
QPushButton[role="primary"]:hover { background: $accent_hover; border-color: $accent_hover; }
QPushButton[role="primary"]:pressed { background: $accent; }
QPushButton[role="primary"]:disabled { background: $border; border-color: $border; color: $muted; }
QPushButton[role="primary"]:focus { border: 2px solid $text; }
QPushButton[role="ghost"] { background: transparent; border: none; }
QPushButton[role="ghost"]:hover { background: $surface2; }
QPushButton[role="nav"] { background: transparent; border: none; border-left: 3px solid transparent; border-radius: 0;
  border-top-right-radius: 14px; border-bottom-right-radius: 14px;
  text-align: left; padding: 9px 12px 9px 19px; font-size: 14px; color: $muted; }
QPushButton[role="nav"]:hover { background: $surface2; color: $text; }
QPushButton[role="nav"]:checked { background: $surface2; border-left: 3px solid $accent; color: $accent; font-weight: 700; }
QPushButton[role="chip"] { background: $surface; border: 1px solid $border; border-radius: 16px; padding: 6px 15px; }
QPushButton[role="chip"]:hover { border-color: $accent; }
QPushButton[role="chip"]:checked { background: $accent; color: $on_accent; border-color: $accent; font-weight: 600; }
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox {
  background: $surface; border: 1px solid $border; border-radius: 9px; padding: 7px 10px;
  selection-background-color: $accent; selection-color: $on_accent; }
QLineEdit:hover, QComboBox:hover, QDateEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover { border-color: $muted; }
QLineEdit#chatComposer { border-radius: 22px; padding: 10px 17px; min-height: 22px; }
QPushButton#chatSend { border-radius: 19px; padding: 8px 18px; }
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QDateEdit:focus,
QSpinBox:focus, QDoubleSpinBox:focus { border-color: $accent; }
QComboBox::drop-down { border: none; width: 26px; }
$combo_arrow
QComboBox QAbstractItemView { background: $surface; border: 1px solid $border; border-radius: 8px;
  selection-background-color: $accent; selection-color: $on_accent; outline: 0; }
QCheckBox { spacing: 9px; }
QCheckBox::indicator { width: 18px; height: 18px; border: 1px solid $border; border-radius: 6px; background: $surface; }
QCheckBox::indicator:hover { border-color: $accent; }
QCheckBox::indicator:checked { background: $accent; border-color: $accent; $check_image }
QTextBrowser { background: $surface; border: 1px solid $border; border-radius: 12px; padding: 8px; }
QTableWidget { background: $surface; alternate-background-color: $surface2; border: 1px solid $border;
  border-radius: 12px; gridline-color: $border; selection-background-color: $accent; selection-color: $on_accent; }
QTableWidget::item { padding: 7px 9px; }
QHeaderView::section { background: $surface2; color: $muted; padding: 8px 8px; border: none;
  border-bottom: 1px solid $border; font-weight: 600; }
QTabWidget::pane { border: 1px solid $border; border-radius: 12px; top: -1px; }
QTabBar::tab { padding: 9px 20px; background: transparent; color: $muted; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: $accent; border-bottom: 2px solid $accent; font-weight: 600; }
QTabBar::tab:hover { color: $text; }
QProgressBar { border: 1px solid $border; border-radius: 6px; background: $surface; height: 12px; }
QProgressBar::chunk { background: $accent; border-radius: 5px; }
QProgressBar#wizprogress { border: none; background: $border; max-height: 4px; min-height: 4px; border-radius: 2px; }
QProgressBar#wizprogress::chunk { border-radius: 2px; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: $border; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: $muted; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; }
QScrollBar::handle:horizontal { background: $border; border-radius: 5px; min-width: 30px; }
QToolTip { background: $surface2; color: $text; border: 1px solid $accent; padding: 5px 7px; border-radius: 6px; }
QStatusBar { background: transparent; color: $muted; }
""")


def _asset_png(name, color, draw_icon):
    """Guarda un icono pequeño como PNG (el QSS solo acepta archivos para 'image:') y devuelve su ruta."""
    from pathlib import Path
    from ..config import STATE_DIR
    d = Path(STATE_DIR) / "cache"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{name}-{color.lstrip('#')}.png"
    if not f.exists():
        draw_icon().save(str(f), "PNG")
    return f.as_posix()


def apply(app, name):
    p = DARK if name == "dark" else LIGHT
    _current["p"] = p
    pal = QPalette()
    c = QColor
    for role, col in [
        (QPalette.ColorRole.Window, p["bg"]), (QPalette.ColorRole.WindowText, p["text"]),
        (QPalette.ColorRole.Base, p["surface"]), (QPalette.ColorRole.AlternateBase, p["surface2"]),
        (QPalette.ColorRole.Text, p["text"]), (QPalette.ColorRole.Button, p["surface2"]),
        (QPalette.ColorRole.ButtonText, p["text"]), (QPalette.ColorRole.Highlight, p["accent"]),
        (QPalette.ColorRole.HighlightedText, p["on_accent"]), (QPalette.ColorRole.ToolTipBase, p["surface2"]),
        (QPalette.ColorRole.ToolTipText, p["text"]), (QPalette.ColorRole.PlaceholderText, p["muted"]),
    ]:
        pal.setColor(role, c(col))
    app.setPalette(pal)
    extra = dict(combo_arrow="", check_image="")
    try:                                        # flecha del combo y marca del check, con los colores del tema
        from . import icons
        arrow = _asset_png("chev", p["muted"], lambda: icons.pixmap("chevron-down", p["muted"], 14, 1.0, 2.2))
        tick = _asset_png("tick", p["on_accent"], lambda: icons.pixmap("check", p["on_accent"], 14, 1.0, 2.6))
        extra["combo_arrow"] = f"QComboBox::down-arrow {{ image: url({arrow}); width: 14px; height: 14px; }}"
        extra["check_image"] = f"image: url({tick});"
    except Exception:  # noqa: BLE001  sin imágenes el tema funciona igual
        pass
    app.setStyleSheet(QSS.substitute({**p, **extra}))
