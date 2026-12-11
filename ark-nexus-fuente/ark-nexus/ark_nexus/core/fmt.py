"""Formato de dinero, fechas y porcentajes (estilo latino: 1.234.567,89)."""
from datetime import date

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
DIAS_SEMANA = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


class MoneyFormat:
    def __init__(self, symbol="$", decimals=0):
        self.symbol = symbol
        self.decimals = decimals

    def __call__(self, value):
        v = round(float(value or 0), self.decimals)
        s = f"{abs(v):,.{self.decimals}f}"
        s = s.replace(",", "\0").replace(".", ",").replace("\0", ".")
        out = f"{self.symbol} {s}"
        return f"\u2212{out}" if v < 0 else out


money = MoneyFormat()


def set_money_format(symbol, decimals):
    money.symbol = symbol or "$"
    money.decimals = int(decimals)


def compact(v):
    """Numero corto para ejes de graficas: 1,5M / 350k."""
    a = abs(v)
    if a >= 1_000_000:
        return f"{v / 1_000_000:.1f}M".replace(".", ",")
    if a >= 1_000:
        return f"{v / 1_000:.0f}k"
    return f"{v:.0f}"


def pct(value, signed=True):
    if value is None:
        return "\u2014"
    s = f"{value:+.1f}%" if signed else f"{value:.1f}%"
    return s.replace(".", ",")


def fmt_date(iso):
    if not iso:
        return "\u2014"
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


def month_label(year, month):
    return f"{MESES[month - 1]} {year}"


def today_iso():
    return date.today().isoformat()


def fecha_larga(d):
    """«jueves 10 de diciembre de 2026», sin depender del idioma del sistema."""
    return f"{DIAS_SEMANA[d.weekday()]} {d.day} de {MESES[d.month - 1]} de {d.year}"
