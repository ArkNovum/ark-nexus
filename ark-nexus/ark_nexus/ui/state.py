from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

from ..core.db import Book
from ..core.fmt import set_money_format
from . import theme


class AppState(QObject):
    """Estado compartido: ajustes, perfil abierto y avisos de cambios."""
    data_changed = Signal()
    profile_changed = Signal()
    theme_changed = Signal()
    plan_offer_changed = Signal(bool)

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.book = None

    def open_profile(self, path):
        if self.book:
            self.book.close()
        self.book = Book(path)
        set_money_format(self.book.symbol, self.book.decimals)
        self.settings.active_profile = Path(path).name
        self.settings.save()
        self.book.take_snapshot()
        self.profile_changed.emit()
        self.data_changed.emit()

    def changed(self):
        """Llamar después de cualquier cambio de datos: refresca todas las pantallas."""
        self.book.take_snapshot()
        self.data_changed.emit()

    def set_theme(self, name):
        self.settings.theme = name
        self.settings.save()
        theme.apply(QApplication.instance(), name)
        self.theme_changed.emit()
