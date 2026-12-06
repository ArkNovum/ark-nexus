"""Iconos vectoriales propios (trazo fino, estilo moderno) que cambian de color con el tema.

Cada icono es un dibujo SVG de 24x24 que se pinta con QtSvg. Si algo falla, la app sigue funcionando
(los botones simplemente quedan sin icono): los iconos nunca deben tumbar la aplicación.
"""
from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QLabel, QPushButton

from . import theme

try:
    from PySide6.QtSvg import QSvgRenderer
except ImportError:  # pragma: no cover
    QSvgRenderer = None

_PATHS = {
    "home": '<path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v9.5h4.5v-5.5h4v5.5h4.5V10"/>',
    "swap": '<path d="M4 8h14"/><path d="m15 4 4 4-4 4"/><path d="M20 16H6"/><path d="m9 12-4 4 4 4"/>',
    "wallet": '<rect x="3" y="6" width="18" height="14" rx="3"/><path d="M3 10h18"/><path d="M6 6l9-2.5v2.5"/>'
              '<circle cx="16.5" cy="15" r="1.2"/>',
    "trend-up": '<path d="m3 17 6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    "trend-down": '<path d="m3 7 6 6 4-4 8 8"/><path d="M15 17h6v-6"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.2"/>',
    "chart": '<path d="M5 20v-8"/><path d="M11 20V5"/><path d="M17 20v-11"/><path d="M3 20.5h18"/>',
    "sparkles": '<path d="m11 3 2 5.5L18.5 10.5 13 12.5 11 18l-2-5.5L3.5 10.5 9 8.5z"/>'
                '<path d="m19 15 .8 2.2 2.2.8-2.2.8L19 21l-.8-2.2-2.2-.8 2.2-.8z"/>',
    "sliders": '<path d="M4 6h9"/><path d="M19 6h1"/><circle cx="16" cy="6" r="2.2"/>'
               '<path d="M4 12h1"/><path d="M11 12h9"/><circle cx="8" cy="12" r="2.2"/>'
               '<path d="M4 18h11"/><path d="M21 18h-1"/><circle cx="17.5" cy="18" r="2.2"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4'
           'M5.6 18.4 7 17M17 7l1.4-1.4"/>',
    "moon": '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.6 9.6a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1.1.9-1.1 1.7"/>'
            '<path d="M12 17.2h.01"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "minus": '<path d="M5 12h14"/>',
    "download": '<path d="M12 4v11"/><path d="m7 11 5 5 5-5"/><path d="M4.5 20h15"/>',
    "table": '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M3 9.5h18M3 14.5h18M9 4v16"/>',
    "folder": '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H9l2 2.2h7.5A2.5 2.5 0 0 1 21 9.7v8.8a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 18.5z"/>',
    "shield": '<path d="M12 3 20 6v6c0 4.8-3.3 7.9-8 9-4.7-1.1-8-4.2-8-9V6z"/><path d="m8.8 12 2.4 2.4 4-4.4"/>',
    "pencil": '<path d="M4 20l1-4.2L16.3 4.5a1.8 1.8 0 0 1 2.5 0l.7.7a1.8 1.8 0 0 1 0 2.5L8.2 19z"/><path d="m14 7 3 3"/>',
    "trash": '<path d="M4 7h16"/><path d="M9 7V4.5h6V7"/><path d="m6 7 1 13h10l1-13"/><path d="M10 11v5M14 11v5"/>',
    "check": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    "alert": '<path d="M12 4 2.8 19.5h18.4z"/><path d="M12 10v4.5"/><path d="M12 17.2h.01"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-6.2 8-6.2s8 2.2 8 6.2"/>',
    "chevron-left": '<path d="m14.5 6-6 6 6 6"/>',
    "chevron-right": '<path d="m9.5 6 6 6-6 6"/>',
    "chevron-down": '<path d="m6 9.5 6 6 6-6"/>',
    "send": '<path d="M4 12 20 4l-6 16-3-7z"/><path d="m11 13 4-4"/>',
    "stop": '<rect x="6.5" y="6.5" width="11" height="11" rx="2.5"/>',
    "book": '<path d="M5 4.5h10a4 4 0 0 1 4 4V20H9a4 4 0 0 1-4-4z"/><path d="M5 16a4 4 0 0 1 4-4h10"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>',
    "refresh": '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4.5V11h-6.5"/>',
    "arrow-down-circle": '<circle cx="12" cy="12" r="9"/><path d="M12 7v10"/><path d="m8 13 4 4 4-4"/>',
    "arrow-up-circle": '<circle cx="12" cy="12" r="9"/><path d="M12 17V7"/><path d="m8 11 4-4 4 4"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/>',
    "cpu": '<rect x="6" y="6" width="12" height="12" rx="2.5"/><rect x="9.5" y="9.5" width="5" height="5" rx="1"/>'
           '<path d="M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3"/>',
    "rocket": '<path d="M5 19c.5-3 1.7-4.4 3.5-5.5"/><path d="M14 4c3.6-.6 6 0 6 0s.6 2.4 0 6c-1.6 2.6-4 4.6-7 5.5l-4.5-4.5C9.4 8 11.4 5.6 14 4z"/>'
              '<circle cx="15" cy="9" r="1.5"/><path d="m8 15-3 1 1-3"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 12.5 9 5 9-5"/><path d="m3 17 9 5 9-5"/>',
    "file": '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5"/>',
    "palette": '<path d="M12 3a9 9 0 1 0 0 18c1.4 0 2-.9 2-1.8 0-1.2-1-1.4-1-2.5 0-.9.7-1.7 1.8-1.7H17a4 4 0 0 0 4-4C21 6.8 17 3 12 3z"/>'
               '<circle cx="7.5" cy="11" r=".9"/><circle cx="10" cy="7.3" r=".9"/><circle cx="14.5" cy="7.3" r=".9"/>',
    "sidebar": '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M9.5 4v16"/>',
    "dot": '<circle cx="12" cy="12" r="3.4"/>',
    "coin": '<circle cx="12" cy="12" r="9"/><path d="M14.8 9.2c-.5-1-1.5-1.5-2.8-1.5-1.6 0-2.7.8-2.7 2 0 3 5.6 1.4 5.6 4.3 0 1.2-1.2 2-2.9 2-1.4 0-2.5-.6-3-1.7"/>'
            '<path d="M12 6v1.7M12 16.3V18"/>',
}

_cache = {}


def has_icon(name):
    return name in _PATHS


def _pixmap(name, color, size, dpr, stroke=1.7):
    key = (name, color, size, round(dpr, 2), stroke)
    pm = _cache.get(key)
    if pm is not None:
        return pm
    px = int(size * dpr)
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    if QSvgRenderer is not None and name in _PATHS:
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
               f'stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{_PATHS[name]}</svg>')
        r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r.render(p, QRectF(0, 0, px, px))
        p.end()
    pm.setDevicePixelRatio(dpr)
    _cache[key] = pm
    return pm


def pixmap(name, color=None, size=20, dpr=1.0, stroke=1.7):
    """QPixmap de un icono (color = '#RRGGBB'; por defecto el color de texto del tema)."""
    try:
        return _pixmap(name, color or theme.palette()["text"], size, dpr, stroke)
    except Exception:  # noqa: BLE001  un icono jamás debe romper la ventana
        return QPixmap()


def icon(name, role=None, size=20, dpr=2.0):
    """QIcon que ya trae los colores correctos para el tema actual.

    role: 'primary' (sobre dorado) | 'nav' (menú lateral: gris dorado, y dorado si está activo) | None.
    """
    pal = theme.palette()
    try:
        ic = QIcon()
        if role == "primary":
            normal = active = on = pal["on_accent"]
            disabled = pal["muted"]
        elif role == "nav":
            normal, active, on, disabled = pal["muted"], pal["accent"], pal["accent"], pal["muted"]
        else:
            normal, active, on, disabled = pal["text"], pal["accent"], pal["accent"], pal["muted"]
        ic.addPixmap(_pixmap(name, normal, size, dpr), QIcon.Mode.Normal, QIcon.State.Off)
        ic.addPixmap(_pixmap(name, active, size, dpr), QIcon.Mode.Active, QIcon.State.Off)
        ic.addPixmap(_pixmap(name, on, size, dpr), QIcon.Mode.Normal, QIcon.State.On)
        ic.addPixmap(_pixmap(name, on, size, dpr), QIcon.Mode.Active, QIcon.State.On)
        ic.addPixmap(_pixmap(name, disabled, size, dpr), QIcon.Mode.Disabled, QIcon.State.Off)
        return ic
    except Exception:  # noqa: BLE001
        return QIcon()


# Icono automático según el texto del botón (así no hay que tocar cada pantalla).
AUTO = [
    ("◀", "chevron-left"), ("▶", "chevron-right"), ("+", "plus"), ("editar", "pencil"), ("eliminar", "trash"),
    ("exportar", "download"), ("respaldar", "shield"), ("renombrar", "pencil"), ("cambiar carpeta", "folder"),
    ("abrir carpeta", "folder"), ("probar", "refresh"), ("enviar", "send"), ("detener", "stop"),
    ("nueva conversación", "plus"), ("buscar modelos", "search"), ("guardar", "check"), ("ver tutorial", "book"),
    ("transferencia", "swap"), ("archivar", "folder"), ("aportar", "plus"), ("definir", "target"),
    ("generar", "table"), ("atrás", "chevron-left"), ("siguiente", "chevron-right"), ("examinar", "folder"),
]


def auto_name(text):
    t = (text or "").strip().lower().lstrip("⇄ ").strip()
    raw = (text or "").strip()
    for key, name in AUTO:
        if raw.startswith(key) or t.startswith(key):
            return name
    return None


def apply_to_button(btn):
    """(Re)aplica el icono de un botón según su propiedad 'iconName' y 'role' (se llama al cambiar de tema)."""
    name = btn.property("iconName")
    if not name:
        return
    role = btn.property("role")
    px = int(btn.property("iconPx") or 18)
    btn.setIconSize(QSize(px, px))
    btn.setIcon(icon(name, role if role in ("primary", "nav") else None, size=px))


def apply_to_label(lb):
    """Pinta el icono de una QLabel (propiedades 'iconName', 'iconPx' y 'iconColor': accent|text|muted)."""
    name = lb.property("iconName")
    if not name:
        return
    size = int(lb.property("iconPx") or 20)
    color = theme.palette().get(lb.property("iconColor") or "accent", theme.palette()["accent"])
    lb.setPixmap(pixmap(name, color, size, 2.0))


def refresh_all(root):
    """Recolorea todos los iconos bajo `root` (se llama cuando cambia el tema)."""
    try:
        for b in root.findChildren(QPushButton):
            apply_to_button(b)
        for lb in root.findChildren(QLabel):
            apply_to_label(lb)
    except Exception:  # noqa: BLE001
        pass
