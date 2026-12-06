from datetime import date
from pathlib import Path

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QSpinBox, QTabWidget, QVBoxLayout, QWidget

from ...core import excel_report, reports as R
from ...core.fmt import MESES, fmt_date, money, pct
from ..widgets import BarChart, button, card, export_table, fill_table, info, label, make_table, notify, page_title


def delta_cells(a, b):
    return [money(a - b), pct(R.pct_change(a, b))]


class ReportesPage(QWidget):
    def __init__(self, state):
        super().__init__()
        self.state = state
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)
        head = QHBoxLayout()
        head.addWidget(page_title("Reportes", "chart"), 1)
        xl = button("Excel completo", "primary", "Guarda un libro de Excel con todas las hojas (posición financiera, "
                                                  "cuentas, activos, pasivos, movimientos…) del año elegido en «Resumen anual»",
                    icon="table")
        xl.clicked.connect(self.export_excel)
        head.addWidget(xl)
        lay.addLayout(head)
        tabs = QTabWidget()
        lay.addWidget(tabs, 1)
        tabs.addTab(self._compare_tab(), "Comparar periodos")
        tabs.addTab(self._year_tab(), "Resumen anual")

    def export_excel(self):
        if not self.state.book:
            return
        try:
            out = excel_report.export_excel(self.state.book, Path(self.state.settings.data_dir) / "Reportes",
                                            self.year.value())
        except Exception as e:  # noqa: BLE001
            return info(self, "No se pudo crear el reporte", str(e))
        notify(self, f"Reporte guardado en {out}")

    # ---------- comparar ----------
    def _compare_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        top = QHBoxLayout()
        self.pairs = R.period_pairs()
        self.combo = QComboBox()
        self.combo.addItems(list(self.pairs))
        self.combo.currentIndexChanged.connect(self.refresh)
        top.addWidget(label("Comparar:", "h2"))
        top.addWidget(self.combo)
        top.addStretch()
        b = button("Exportar CSV")
        b.clicked.connect(lambda: export_table(self, self.cat_table, "comparacion-categorias.csv"))
        top.addWidget(b)
        lay.addLayout(top)
        self.range_lbl = label("", "muted")
        lay.addWidget(self.range_lbl)
        lay.addWidget(label("Los ingresos y gastos se calculan desde los movimientos guardados; las transferencias entre "
                            "cuentas no cuentan como ingreso ni gasto. El ahorro neto es ingresos menos gastos.",
                            "muted", wrap=True))
        row = QHBoxLayout()
        row.setSpacing(12)
        self.sum_table = make_table(["Concepto", "Periodo A", "Periodo B", "Diferencia", "Cambio"], stretch_col=0)
        self.sum_table.setMaximumHeight(170)
        self.chart = BarChart(190)
        row.addWidget(card("Resumen", self.sum_table), 3)
        row.addWidget(card("Ingresos y gastos", self.chart), 2)
        lay.addLayout(row)
        self.cat_table = make_table(["Categoría de gasto", "Periodo A", "Periodo B", "Diferencia", "Cambio"], stretch_col=0)
        lay.addWidget(self.cat_table, 1)
        return w

    # ---------- anual ----------
    def _year_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        top = QHBoxLayout()
        self.year = QSpinBox()
        self.year.setRange(2000, 2100)
        self.year.setValue(date.today().year)
        self.year.valueChanged.connect(self.refresh)
        top.addWidget(label("Año:", "h2"))
        top.addWidget(self.year)
        top.addStretch()
        lay.addWidget(label("El resumen agrupa los movimientos por fecha y categoría. Los saldos de cuentas y patrimonio "
                            "se consultan en las otras hojas del reporte completo.", "muted", wrap=True))
        b = button("Exportar CSV")
        b.clicked.connect(lambda: export_table(self, self.year_table, "resumen-anual.csv"))
        top.addWidget(b)
        lay.addLayout(top)
        self.year_chart = BarChart(200)
        lay.addWidget(card("Mes a mes", self.year_chart))
        self.year_table = make_table(["Mes", "Ingresos", "Gastos", "Ahorro neto", "% ahorro"], stretch_col=0)
        lay.addWidget(self.year_table, 1)
        return w

    def refresh(self, *_):
        b = self.state.book
        if not b:
            return
        a, bb = self.pairs[self.combo.currentText()]
        self.range_lbl.setText(f"Periodo A: {fmt_date(a[0])} – {fmt_date(a[1])}     |     "
                               f"Periodo B: {fmt_date(bb[0])} – {fmt_date(bb[1])}")
        sa, sb = R.summary(b, *a), R.summary(b, *bb)
        rows = [["Ingresos", money(sa["income"]), money(sb["income"])] + delta_cells(sa["income"], sb["income"]),
                ["Gastos", money(sa["expense"]), money(sb["expense"])] + delta_cells(sa["expense"], sb["expense"]),
                ["Ahorro neto", money(sa["net"]), money(sb["net"])] + delta_cells(sa["net"], sb["net"]),
                ["Movimientos", sa["count"], sb["count"], sa["count"] - sb["count"], ""]]
        fill_table(self.sum_table, rows, right=(1, 2, 3, 4))
        self.chart.set_data(["Ingresos", "Gastos"], [("Periodo A", [sa["income"], sa["expense"]], "solid"),
                                                     ("Periodo B", [sb["income"], sb["expense"]], "outline")])
        cats = R.compare_categories(b, a, bb, "expense")
        fill_table(self.cat_table, [[c["name"], money(c["a"]), money(c["b"])] + delta_cells(c["a"], c["b"]) for c in cats],
                   right=(1, 2, 3, 4))

        months = R.year_months(b, self.year.value())
        self.year_chart.set_data([m[:3] for m in MESES], [("Ingresos", [x["income"] for x in months], "solid"),
                                                          ("Gastos", [x["expense"] for x in months], "outline")])
        rows = [[MESES[x["month"] - 1].capitalize(), money(x["income"]), money(x["expense"]), money(x["net"]),
                 pct(x["net"] / x["income"] * 100, False) if x["income"] else "—"] for x in months]
        ti, te = sum(x["income"] for x in months), sum(x["expense"] for x in months)
        rows.append(["TOTAL", money(ti), money(te), money(ti - te), pct((ti - te) / ti * 100, False) if ti else "—"])
        fill_table(self.year_table, rows, right=(1, 2, 3, 4))
