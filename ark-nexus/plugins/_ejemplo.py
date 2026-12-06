"""Ejemplo de extensión para ARK NEXUS (este archivo NO se carga porque empieza con «_»).

Para crear la tuya:
  1. Copia este archivo con otro nombre SIN guion bajo, p. ej. `mi_calculadora.py`,
     a la carpeta  ~/.config/ark-nexus/plugins/   (sobrevive a las actualizaciones)
     o a la carpeta  plugins/  de la app.
  2. Reinicia ARK NEXUS: aparecerá un botón nuevo en la barra lateral.

Tu extensión recibe `state`:
  state.book                  -> el perfil abierto (SQLite): book.conn.execute("SELECT ...")
  state.data_changed          -> señal que se emite cuando cambian los datos
  state.changed()             -> llámala tras modificar datos para refrescar toda la app
"""
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class EjemploPage(QWidget):
    def __init__(self, state):
        super().__init__()
        self.state = state
        lay = QVBoxLayout(self)
        self.lbl = QLabel()
        lay.addWidget(self.lbl)

    def refresh(self):                      # opcional: se llama al mostrar la página
        n = self.state.book.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        self.lbl.setText(f"Tienes {n} movimientos registrados.")


PLUGIN = {
    "name": "Ejemplo",                      # texto del botón
    "glyph": "✚",                           # símbolo del botón
    "create": lambda state: EjemploPage(state),
}
