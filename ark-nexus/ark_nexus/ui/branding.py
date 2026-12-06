"""Marca «POWERED BY ARK NOVUM»: una sola línea (con «ARK NOVUM» en dorado) y, debajo, el logo pequeño.

>>> PARA CAMBIAR EL LOGO <<<
Reemplaza el archivo  assets/ark_novum_logo.png  (PNG con fondo transparente, de ~400-500 px de ancho)
o cambia la ruta aquí abajo. Si el archivo no existe, se muestra solo el texto.
Después ejecuta ./install.sh otra vez para actualizar la app instalada.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..config import ASSETS_DIR

POWERED_BY_IMAGE = ASSETS_DIR / "ark_novum_logo.png"   # <-- AQUÍ va el logo
POWERED_BY_KICKER = "POWERED BY"
POWERED_BY_BRAND = "ARK NOVUM"


def _spaced(lb, point_size, spacing, bold=True):
    f = QFont(lb.font())
    f.setPointSizeF(point_size)
    f.setBold(bold)
    f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    lb.setFont(f)


class PoweredBy(QWidget):
    """Bloque de marca: línea fina, texto «POWERED BY ARK NOVUM» (opcional) y logo pequeño."""

    def __init__(self, image_width=96, show_line=True, show_text=True):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(5)
        if show_line:
            line = QFrame()
            line.setObjectName("hair")
            lay.addWidget(line)
            lay.addSpacing(7)

        if show_text:                          # «POWERED BY ARK NOVUM» en una sola línea (Ajustes → Acerca de)
            row = QHBoxLayout()
            row.setSpacing(6)
            row.addStretch()
            kicker = QLabel(POWERED_BY_KICKER)
            kicker.setProperty("role", "kicker")
            _spaced(kicker, 7, 2.0)
            brand = QLabel(POWERED_BY_BRAND)
            brand.setProperty("role", "brand")
            _spaced(brand, 9, 2.0)
            row.addWidget(kicker)
            row.addWidget(brand)
            row.addStretch()
            lay.addLayout(row)

        self.img = None
        if POWERED_BY_IMAGE.exists():
            pm = QPixmap(str(POWERED_BY_IMAGE))
            if not pm.isNull():
                dpr = 2.0                      # nítido también en pantallas de alta densidad
                scaled = pm.scaledToWidth(int(image_width * dpr), Qt.TransformationMode.SmoothTransformation)
                scaled.setDevicePixelRatio(dpr)
                self.img = QLabel()
                self.img.setPixmap(scaled)
                self.img.setAlignment(Qt.AlignmentFlag.AlignCenter)
                lay.addWidget(self.img)

    def set_compact(self, compact):
        """En ventanas bajitas se oculta el logo."""
        if self.img is not None:
            self.img.setVisible(not compact)
