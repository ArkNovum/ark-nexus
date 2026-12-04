"""Reporte en Excel (.xlsx) por hojas: posición financiera, cuentas, activos, pasivos, ingresos y gastos,
categorías por mes, mayores movimientos, movimientos, metas y evolución del patrimonio.

Los totales son fórmulas de Excel (se recalculan si editas valores). No depende de Qt: se puede probar sin interfaz.
"""
from datetime import date, datetime
from pathlib import Path

from .fmt import MESES
from .profiles import slugify

try:  # openpyxl se instala con requirements.txt; si falta, la app avisa con un mensaje claro
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, LineChart, Reference
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    HAS_OPENPYXL = True
except ImportError:  # pragma: no cover
    HAS_OPENPYXL = False

GOLD, BLACK, CREAM, SAND, GREY = "D4AF37", "0A0A0A", "FFF8E1", "F7F0D8", "6B6B6B"
KIND_LABELS = {"income": "Ingreso", "expense": "Gasto", "transfer": "Transferencia"}
ACCOUNT_TYPES = {"cash": "Efectivo", "bank": "Cuenta bancaria", "savings": "Ahorros",
                 "card": "Tarjeta de crédito", "invest": "Inversión", "other": "Otra"}
BUCKETS = {"need": "Necesidad", "want": "Deseo", "save": "Ahorro", "": "Sin grupo"}
SHEETS = ["Portada", "Posición financiera", "Cuentas", "Activos", "Pasivos", "Ingresos y gastos",
          "Categorías por mes", "Por categoría", "Mayores movimientos", "Movimientos", "Metas",
          "Evolución patrimonio"]
MES_CORTO = [m[:3].capitalize() for m in MESES]


# ------------------------------------------------------------------ utilidades de datos
def cutoff_for(year, today=None):
    """Fecha de corte: 31 de diciembre del año, o hoy si el año aún no termina."""
    today = today or date.today()
    return date(year, 12, 31) if year < today.year else today


def _d(iso):
    try:
        return datetime.strptime(iso, "%Y-%m-%d").date() if iso else None
    except ValueError:
        return None


def account_balances_at(book, cutoff):
    """[(cuenta, ingresos, gastos, transf_salida, transf_entrada, saldo)] a la fecha de corte."""
    iso = cutoff.isoformat()
    out = []
    for a in book.list_accounts(include_archived=True):
        def s(col, kind):
            return book.conn.execute(
                f"SELECT COALESCE(SUM(amount),0) FROM transactions WHERE {col}=? AND date<=? AND kind=?",
                (a["id"], iso, kind)).fetchone()[0]
        inc, exp = s("account_id", "income"), s("account_id", "expense")
        t_out, t_in = s("account_id", "transfer"), s("to_account_id", "transfer")
        out.append((a, inc, exp, t_out, t_in, a["initial_balance"] + inc - exp - t_out + t_in))
    return out


# ------------------------------------------------------------------ estilos
def _styles(symbol, decimals):
    dp = "" if int(decimals) == 0 else "." + "0" * int(decimals)
    sym = str(symbol).replace('"', "")
    return dict(
        money=f'"{sym}" #,##0{dp};[Red]-"{sym}" #,##0{dp}',
        pct="0.0%", date="DD/MM/YYYY", num="#,##0", dec1="0.0", ratio='0.00"x"',
        title=Font(name="Calibri", size=18, bold=True, color=GOLD),
        sub=Font(name="Calibri", size=10, color=GREY),
        head_font=Font(name="Calibri", size=11, bold=True, color=GOLD),
        head_fill=PatternFill("solid", fgColor=BLACK),
        section_font=Font(name="Calibri", size=11, bold=True, color=BLACK),
        section_fill=PatternFill("solid", fgColor=GOLD),
        total_font=Font(name="Calibri", size=11, bold=True, color=BLACK),
        total_fill=PatternFill("solid", fgColor=SAND),
        band=PatternFill("solid", fgColor=CREAM),
        line=Border(bottom=Side(style="thin", color="E4D6A2")),
        top_line=Border(top=Side(style="medium", color=GOLD)),
    )


class _Sheet:
    """Ayudante para escribir tablas con el estilo negro y dorado."""

    def __init__(self, ws, st, title, sub=""):
        self.ws, self.st = ws, st
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.tabColor = GOLD
        ws["A1"] = title
        ws["A1"].font = st["title"]
        ws.row_dimensions[1].height = 28
        if sub:
            ws["A2"] = sub
            ws["A2"].font = st["sub"]
        self.row = 4
        self.widths = {}

    def _w(self, col, value):
        if isinstance(value, str) and value.startswith("="):
            n = 12
        elif isinstance(value, (date, datetime)):
            n = 10
        else:
            n = len(str(value)) if value is not None else 0
        self.widths[col] = max(self.widths.get(col, 8), min(n + 3, 58))

    def header(self, heads, row=None):
        r = row or self.row
        for i, h in enumerate(heads, 1):
            c = self.ws.cell(r, i, h)
            c.font, c.fill = self.st["head_font"], self.st["head_fill"]
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            self._w(i, h)
        self.ws.row_dimensions[r].height = 24
        self.row = r + 1
        return r

    def section(self, text, ncols):
        for i in range(1, ncols + 1):
            self.ws.cell(self.row, i).fill = self.st["section_fill"]
        c = self.ws.cell(self.row, 1, text)
        c.font = self.st["section_font"]
        self.row += 1

    def add(self, values, fmts=None, band=False):
        """Escribe una fila. fmts = {indice_columna_1_based: formato}."""
        r = self.row
        for i, v in enumerate(values, 1):
            c = self.ws.cell(r, i, v)
            c.border = self.st["line"]
            if band:
                c.fill = self.st["band"]
            if fmts and i in fmts:
                c.number_format = fmts[i]
                c.alignment = Alignment(horizontal="right")
            self._w(i, v)
        self.row += 1
        return r

    def total(self, values, fmts=None):
        r = self.row
        for i, v in enumerate(values, 1):
            c = self.ws.cell(r, i, v)
            c.font, c.fill, c.border = self.st["total_font"], self.st["total_fill"], self.st["top_line"]
            if fmts and i in fmts:
                c.number_format = fmts[i]
                c.alignment = Alignment(horizontal="right")
        self.row += 1
        return r

    def gap(self, n=1):
        self.row += n

    def finish(self, min_width=10):
        for col, w in self.widths.items():
            self.ws.column_dimensions[get_column_letter(col)].width = max(min_width, w)


def _col(n):
    return get_column_letter(n)


# ------------------------------------------------------------------ construcción del libro
def build_workbook(book, year=None, today=None):
    if not HAS_OPENPYXL:
        raise RuntimeError("Falta la librería openpyxl. Ejecuta ./install.sh otra vez para instalarla.")
    today = today or date.today()
    year = int(year or today.year)
    cutoff = cutoff_for(year, today)
    st = _styles(book.symbol, book.decimals)
    M, P, D, N = st["money"], st["pct"], st["date"], st["num"]
    y1, y2 = f"{year}-01-01", min(f"{year}-12-31", cutoff.isoformat())
    iso_cut = cutoff.isoformat()
    months_elapsed = 12 if year < today.year else today.month
    q = book.conn.execute
    # meses para los promedios: el mes en curso solo cuenta si ya tiene movimientos
    avg_months = months_elapsed
    if year == today.year and not q("SELECT 1 FROM transactions WHERE kind IN('income','expense') AND substr(date,1,7)=?",
                                    (f"{year:04d}-{today.month:02d}",)).fetchone():
        avg_months = max(1, months_elapsed - 1)

    wb = Workbook()
    wb.remove(wb.active)
    sheets = {name: wb.create_sheet(name) for name in SHEETS}

    # ---- datos base
    balances = account_balances_at(book, cutoff)
    assets = [a for a in book.all("assets") if not _d(a["acquired_on"]) or _d(a["acquired_on"]) <= cutoff]
    liabilities = book.all("liabilities")
    txs = q("SELECT t.id, t.date, t.kind, t.amount, t.description, t.tags, COALESCE(c.name,'') cat, "
            "COALESCE(c.bucket,'') bucket, a.name acc, COALESCE(ta.name,'') to_acc FROM transactions t "
            "LEFT JOIN categories c ON c.id=t.category_id JOIN accounts a ON a.id=t.account_id "
            "LEFT JOIN accounts ta ON ta.id=t.to_account_id WHERE t.date BETWEEN ? AND ? ORDER BY t.date, t.id",
            (y1, y2)).fetchall()

    # ================= Ingresos y gastos (mes a mes)
    def month_data(y, last):
        out = {}
        for r in q("SELECT substr(date,1,7) ym, kind, SUM(amount) t, COUNT(*) n FROM transactions "
                   "WHERE kind IN('income','expense') AND date BETWEEN ? AND ? GROUP BY ym, kind",
                   (f"{y}-01-01", last)):
            out[(r["ym"], r["kind"])] = (r["t"], r["n"])
        return out

    cur, prev = month_data(year, y2), month_data(year - 1, f"{year - 1}-12-31")
    s = _Sheet(sheets["Ingresos y gastos"], st, f"Ingresos y gastos {year}")
    hr = s.header(["Mes", "Ingresos", "Gastos", "Ahorro neto", "% de ahorro", "Ahorro acumulado", "Nº movimientos",
                   f"Ingresos {year - 1}", f"Gastos {year - 1}", "Variación de gastos"])
    first = s.row
    for m in range(1, 13):
        r = s.row
        ym, pym = f"{year:04d}-{m:02d}", f"{year - 1:04d}-{m:02d}"
        inc, exp = cur.get((ym, "income"), (0, 0)), cur.get((ym, "expense"), (0, 0))
        s.add([MESES[m - 1].capitalize(), inc[0], exp[0], f"=B{r}-C{r}", f'=IF(B{r}=0,"",D{r}/B{r})',
               f"=SUM(D${first}:D{r})", inc[1] + exp[1], prev.get((pym, "income"), (0, 0))[0],
               prev.get((pym, "expense"), (0, 0))[0], f'=IF(I{r}=0,"",C{r}/I{r}-1)'],
              {2: M, 3: M, 4: M, 5: P, 6: M, 7: N, 8: M, 9: M, 10: P}, band=m % 2 == 0)
    last = s.row - 1
    tr = s.total(["TOTAL " + str(year), f"=SUM(B{first}:B{last})", f"=SUM(C{first}:C{last})",
                  f"=SUM(D{first}:D{last})", f'=IF(B{s.row}=0,"",D{s.row}/B{s.row})', "",
                  f"=SUM(G{first}:G{last})", f"=SUM(H{first}:H{last})", f"=SUM(I{first}:I{last})",
                  f'=IF(I{s.row}=0,"",C{s.row}/I{s.row}-1)'], {2: M, 3: M, 4: M, 5: P, 7: N, 8: M, 9: M, 10: P})
    s.total([f"PROMEDIO MENSUAL ({avg_months} meses)", f"=B{tr}/{avg_months}", f"=C{tr}/{avg_months}",
             f"=D{tr}/{avg_months}", "", "", f"=G{tr}/{avg_months}"], {2: M, 3: M, 4: M, 7: "#,##0.0"})
    s.gap()
    for label, col in (("Mes de mayor ingreso", "B"), ("Mes de mayor gasto", "C"), ("Mes de mayor ahorro", "D")):
        r = s.row
        rng = f"{col}${first}:{col}${last}"
        s.add([label, f'=IF(MAX({rng})=0,"",INDEX(A${first}:A${last},MATCH(MAX({rng}),{rng},0)))',
               f"=MAX({rng})"], {3: M})
    ch = BarChart()
    ch.type, ch.style, ch.title = "col", 10, f"Ingresos vs gastos {year}"
    ch.add_data(Reference(sheets["Ingresos y gastos"], min_col=2, max_col=3, min_row=hr, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(sheets["Ingresos y gastos"], min_col=1, min_row=first, max_row=last))
    ch.series[0].graphicalProperties.solidFill = GOLD
    ch.series[1].graphicalProperties.solidFill = "7A7A7A"
    ch.height, ch.width = 9, 18
    sheets["Ingresos y gastos"].add_chart(ch, "L4")
    sheets["Ingresos y gastos"].freeze_panes = f"B{hr + 1}"
    s.finish(13)
    inc_ref, exp_ref = f"'Ingresos y gastos'!B{tr}", f"'Ingresos y gastos'!C{tr}"

    # ================= Cuentas
    yr = {}
    for r in q("SELECT account_id, kind, SUM(amount) t FROM transactions WHERE kind IN('income','expense') "
               "AND date BETWEEN ? AND ? GROUP BY account_id, kind", (y1, y2)):
        yr[(r["account_id"], r["kind"])] = r["t"]
    cnt = {r[0]: r[1] for r in q(
        "SELECT a, COUNT(*) FROM (SELECT account_id a FROM transactions WHERE date BETWEEN ? AND ? UNION ALL "
        "SELECT to_account_id FROM transactions WHERE to_account_id IS NOT NULL AND date BETWEEN ? AND ?) GROUP BY a",
        (y1, y2, y1, y2))}
    s = _Sheet(sheets["Cuentas"], st, "Cuentas", f"Saldos al {cutoff:%d/%m/%Y}")
    hr = s.header(["Cuenta", "Tipo", "Estado", "Saldo inicial", "Ingresos (histórico)", "Gastos (histórico)",
                   "Transferencias salida", "Transferencias entrada", "Saldo al corte", "Peso",
                   f"Ingresos {year}", f"Gastos {year}", f"Movimientos {year}"])
    first = s.row
    n_acc = len(balances)
    for i, (a, inc, exp, tout, tin, bal) in enumerate(balances):
        r = s.row
        s.add([a["name"], ACCOUNT_TYPES.get(a["type"], a["type"]), "Archivada" if a["archived"] else "Activa",
               a["initial_balance"], inc, exp, tout, tin, f"=D{r}+E{r}-F{r}-G{r}+H{r}",
               f'=IF(I${first + n_acc}=0,"",I{r}/I${first + n_acc})', yr.get((a["id"], "income"), 0),
               yr.get((a["id"], "expense"), 0), cnt.get(a["id"], 0)],
              {4: M, 5: M, 6: M, 7: M, 8: M, 9: M, 10: P, 11: M, 12: M, 13: N}, band=i % 2 == 1)
    if balances:
        last = s.row - 1
        s.total(["TOTAL", "", ""] + [f"=SUM({c}{first}:{c}{last})" for c in "DEFGHI"] + ["", ] +
                [f"=SUM({c}{first}:{c}{last})" for c in "KLM"],
                {4: M, 5: M, 6: M, 7: M, 8: M, 9: M, 11: M, 12: M, 13: N})
        cash_ref = f"'Cuentas'!I{s.row - 1}"
    else:
        s.add(["Sin cuentas"])
        cash_ref = "0"
    sheets["Cuentas"].freeze_panes = f"B{hr + 1}"
    s.finish()

    # ================= Activos
    s = _Sheet(sheets["Activos"], st, "Activos", f"Al {cutoff:%d/%m/%Y}")
    hr = s.header(["Activo", "Tipo", "Valor", "Peso", "Fecha de adquisición", "Años de tenencia", "Notas"])
    first, n = s.row, len(assets)
    for i, a in enumerate(assets):
        r = s.row
        acq = _d(a["acquired_on"])
        s.add([a["name"], a["kind"], a["value"], f'=IF(C${first + n}=0,"",C{r}/C${first + n})', acq,
               round((cutoff - acq).days / 365.25, 1) if acq else "", a["notes"] or ""],
              {3: M, 4: P, 5: D, 6: "0.0"}, band=i % 2 == 1)
    if assets:
        last = s.row - 1
        s.total(["TOTAL ACTIVOS", "", f"=SUM(C{first}:C{last})", f"=SUM(D{first}:D{last})", "", "", ""], {3: M, 4: P})
        assets_total_ref = f"'Activos'!C{s.row - 1}"
        s.gap()
        s.section("RESUMEN POR TIPO", 7)
        s.header(["Tipo", "", "Valor", "Peso"])
        ftype = s.row
        kinds = sorted({a["kind"] for a in assets})
        for k in kinds:
            r = s.row
            s.add([k, "", f"=SUMIF(B${first}:B${last},A{r},C${first}:C${last})",
                   f'=IF(C${ftype + len(kinds)}=0,"",C{r}/C${ftype + len(kinds)})'], {3: M, 4: P})
        s.total(["TOTAL", "", f"=SUM(C{ftype}:C{s.row - 1})", f"=SUM(D{ftype}:D{s.row - 1})"], {3: M, 4: P})
    else:
        s.add(["Sin activos registrados"])
        assets_total_ref = "0"
    sheets["Activos"].freeze_panes = f"B{hr + 1}"
    s.finish()

    # ================= Pasivos
    s = _Sheet(sheets["Pasivos"], st, "Pasivos", f"Saldos registrados al {cutoff:%d/%m/%Y}")
    hr = s.header(["Pasivo", "Tipo", "Saldo", "Peso", "Interés anual (%)", "Interés mensual aprox.", "Cuota mensual",
                   "Meses para pagar (aprox.)", "Día de pago", "Notas"])
    first, n = s.row, len(liabilities)
    for i, l in enumerate(liabilities):
        r = s.row
        s.add([l["name"], l["kind"], l["balance"], f'=IF(C${first + n}=0,"",C{r}/C${first + n})',
               l["interest_rate"] or 0, f"=C{r}*E{r}/100/12", l["monthly_payment"] or 0,
               f'=IF(G{r}>0,IFERROR(ROUNDUP(NPER(E{r}/1200,-G{r},C{r}),0),"No alcanza"),"")',
               l["due_day"] or "", l["notes"] or ""],
              {3: M, 4: P, 5: "0.00", 6: M, 7: M, 8: N}, band=i % 2 == 1)
    if liabilities:
        last = s.row - 1
        s.total(["TOTAL PASIVOS", "", f"=SUM(C{first}:C{last})", f"=SUM(D{first}:D{last})", "",
                 f"=SUM(F{first}:F{last})", f"=SUM(G{first}:G{last})", "", "", ""], {3: M, 4: P, 6: M, 7: M})
        liab_total_ref = f"'Pasivos'!C{s.row - 1}"
        s.gap()
        s.section("RESUMEN POR TIPO", 10)
        s.header(["Tipo", "", "Saldo", "Peso"])
        ftype = s.row
        kinds = sorted({l["kind"] for l in liabilities})
        for k in kinds:
            r = s.row
            s.add([k, "", f"=SUMIF(B${first}:B${last},A{r},C${first}:C${last})",
                   f'=IF(C${ftype + len(kinds)}=0,"",C{r}/C${ftype + len(kinds)})'], {3: M, 4: P})
        s.total(["TOTAL", "", f"=SUM(C{ftype}:C{s.row - 1})", f"=SUM(D{ftype}:D{s.row - 1})"], {3: M, 4: P})
    else:
        s.add(["Sin pasivos registrados"])
        liab_total_ref = "0"
    sheets["Pasivos"].freeze_panes = f"B{hr + 1}"
    s.finish()

    # ================= Posición financiera
    s = _Sheet(sheets["Posición financiera"], st, "Posición financiera", f"{book.name} · corte {cutoff:%d/%m/%Y}")
    hr = s.header(["Concepto", "Detalle", "Valor", "Peso"])
    s.section("ACTIVOS", 4)
    s.section("Efectivo y cuentas", 4)
    f1, rows_a = s.row, []
    for a, *_rest, bal in balances:
        rows_a.append(s.add([a["name"], ACCOUNT_TYPES.get(a["type"], a["type"]), bal], {3: M}))
    if not balances:
        s.add(["Sin cuentas", "", 0], {3: M})
    cash_row = s.total(["Subtotal efectivo y cuentas", "", f"=SUM(C{f1}:C{s.row - 1})"], {3: M})
    s.section("Otros activos", 4)
    f2 = s.row
    for a in assets:
        rows_a.append(s.add([a["name"], a["kind"], a["value"]], {3: M}))
    if not assets:
        s.add(["Sin otros activos", "", 0], {3: M})
    oth_row = s.total(["Subtotal otros activos", "", f"=SUM(C{f2}:C{s.row - 1})"], {3: M})
    tot_a = s.total(["TOTAL ACTIVOS", "", f"=C{cash_row}+C{oth_row}"], {3: M})
    s.gap()
    s.section("PASIVOS", 4)
    f3, rows_p = s.row, []
    for l in liabilities:
        rows_p.append(s.add([l["name"], l["kind"], l["balance"]], {3: M}))
    if not liabilities:
        s.add(["Sin deudas registradas", "", 0], {3: M})
    tot_p = s.total(["TOTAL PASIVOS", "", f"=SUM(C{f3}:C{s.row - 1})"], {3: M})
    s.gap()
    net_row = s.total(["PATRIMONIO NETO", "", f"=C{tot_a}-C{tot_p}"], {3: M})
    for c in (1, 3):
        s.ws.cell(net_row, c).font = Font(name="Calibri", size=12, bold=True, color=BLACK)
    for r in rows_a:                                      # peso de cada partida sobre el total
        c = s.ws.cell(r, 4, f'=IF(C${tot_a}=0,"",C{r}/C${tot_a})')
        c.number_format, c.border = P, st["line"]
    for r in rows_p:
        c = s.ws.cell(r, 4, f'=IF(C${tot_p}=0,"",C{r}/C${tot_p})')
        c.number_format, c.border = P, st["line"]
    s.gap()
    s.section("INDICADORES", 4)
    avg_exp = f"{exp_ref}/{avg_months}"
    s.add(["Endeudamiento (pasivos / activos)", "", f'=IF(C{tot_a}=0,"",C{tot_p}/C{tot_a})'], {3: P})
    s.add(["Liquidez (efectivo / pasivos)", "", f'=IF(C{tot_p}=0,"",C{cash_row}/C{tot_p})'], {3: st["ratio"]})
    s.add(["Gasto mensual promedio", "", f"={avg_exp}"], {3: M})
    s.add(["Meses de gasto cubiertos con efectivo", "", f'=IF({exp_ref}=0,"",C{cash_row}/({avg_exp}))'], {3: st["dec1"]})
    s.add([f"Tasa de ahorro {year}", "", f'=IF({inc_ref}=0,"",({inc_ref}-{exp_ref})/{inc_ref})'], {3: P})
    sheets["Posición financiera"].freeze_panes = f"A{hr + 1}"
    s.finish(14)
    net_ref = f"'Posición financiera'!C{net_row}"
    tot_a_ref, tot_p_ref = f"'Posición financiera'!C{tot_a}", f"'Posición financiera'!C{tot_p}"

    # ================= Categorías por mes
    s = _Sheet(sheets["Categorías por mes"], st, f"Categorías por mes {year}")
    heads = ["Categoría"] + MES_CORTO + ["Total", "% del total", "Promedio mensual"]
    for kind, title in (("income", "INGRESOS"), ("expense", "GASTOS")):
        s.section(title, len(heads))
        hr = s.header(heads)
        cats = {}
        for r in q("SELECT COALESCE(c.name,'Sin categoría') name, substr(t.date,6,2) m, SUM(t.amount) tot "
                   "FROM transactions t LEFT JOIN categories c ON c.id=t.category_id WHERE t.kind=? "
                   "AND t.date BETWEEN ? AND ? GROUP BY name, m", (kind, y1, y2)):
            cats.setdefault(r["name"], {})[int(r["m"])] = r["tot"]
        order = sorted(cats, key=lambda k: -sum(cats[k].values()))
        first = s.row
        tot_row = first + len(order)
        for i, name in enumerate(order):
            r = s.row
            s.add([name] + [cats[name].get(m, 0) for m in range(1, 13)] +
                  [f"=SUM(B{r}:M{r})", f'=IF(N${tot_row}=0,"",N{r}/N${tot_row})', f"=N{r}/{avg_months}"],
                  {**{c: M for c in range(2, 15)}, 15: P, 16: M}, band=i % 2 == 1)
        if order:
            s.total(["TOTAL"] + [f"=SUM({_col(c)}{first}:{_col(c)}{tot_row - 1})" for c in range(2, 15)] +
                    [f"=SUM(O{first}:O{tot_row - 1})", f"=N{tot_row}/{avg_months}"],
                    {**{c: M for c in range(2, 15)}, 15: P, 16: M})
        else:
            s.add(["Sin movimientos"])
        s.gap()
    sheets["Categorías por mes"].freeze_panes = "B4"
    s.finish(12)

    # ================= Por categoría
    s = _Sheet(sheets["Por categoría"], st, f"Por categoría {year}")
    for kind, title in (("income", "INGRESOS"), ("expense", "GASTOS")):
        s.section(title, 10)
        s.header(["Categoría", "Grupo", "Total del año", "% del total", "Nº movimientos", "Promedio por movimiento",
                  "Mayor movimiento"] + (["Presupuesto del periodo", "Diferencia", "% del presupuesto"]
                                         if kind == "expense" else []))
        rows = q("SELECT COALESCE(c.name,'Sin categoría') name, COALESCE(c.bucket,'') bucket, "
                 "COALESCE(c.monthly_budget,0) budget, SUM(t.amount) total, COUNT(*) n, MAX(t.amount) mx "
                 "FROM transactions t LEFT JOIN categories c ON c.id=t.category_id WHERE t.kind=? "
                 "AND t.date BETWEEN ? AND ? GROUP BY name, bucket, budget ORDER BY total DESC",
                 (kind, y1, y2)).fetchall()
        first, tot_row = s.row, s.row + len(rows)
        for i, r in enumerate(rows):
            rr = s.row
            budget = r["budget"] * months_elapsed if kind == "expense" and r["budget"] else ""
            vals = [r["name"], BUCKETS.get(r["bucket"], "") if kind == "expense" else "", r["total"],
                    f'=IF(C${tot_row}=0,"",C{rr}/C${tot_row})', r["n"], f"=C{rr}/E{rr}", r["mx"]]
            if kind == "expense":
                vals += [budget, f"=H{rr}-C{rr}" if budget else "", f"=C{rr}/H{rr}" if budget else ""]
            s.add(vals, {3: M, 4: P, 5: N, 6: M, 7: M, 8: M, 9: M, 10: P}, band=i % 2 == 1)
        if rows:
            tv = ["TOTAL", "", f"=SUM(C{first}:C{tot_row - 1})", f"=SUM(D{first}:D{tot_row - 1})",
                  f"=SUM(E{first}:E{tot_row - 1})", f"=C{tot_row}/E{tot_row}", f"=MAX(G{first}:G{tot_row - 1})"]
            if kind == "expense":
                tv += [f"=SUM(H{first}:H{tot_row - 1})", "", ""]
            s.total(tv, {3: M, 4: P, 5: N, 6: M, 7: M, 8: M})
        else:
            s.add(["Sin movimientos en este año"])
        s.gap()
    s.section("DISTRIBUCIÓN 50/30/20 DEL GASTO", 10)
    s.header(["Grupo", "", "Gasto del año", "% de los ingresos", "Meta", "Diferencia (puntos)"])
    for key, goal in (("need", 0.5), ("want", 0.3), ("save", 0.2), ("", None)):
        v = q("SELECT COALESCE(SUM(t.amount),0) FROM transactions t LEFT JOIN categories c ON c.id=t.category_id "
              "WHERE t.kind='expense' AND COALESCE(c.bucket,'')=? AND t.date BETWEEN ? AND ?",
              (key, y1, y2)).fetchone()[0]
        rr = s.row
        s.add([BUCKETS[key], "", v, f'=IF({inc_ref}=0,"",C{rr}/{inc_ref})', goal if goal is not None else "",
               f'=IF(OR(D{rr}="",E{rr}=""),"",D{rr}-E{rr})'], {3: M, 4: P, 5: "0%", 6: P})
    s.finish(14)

    # ================= Mayores movimientos
    s = _Sheet(sheets["Mayores movimientos"], st, f"Mayores movimientos {year}")
    for kind, title, limit, tot_ref in (("expense", "MAYORES GASTOS", 15, exp_ref), ("income", "MAYORES INGRESOS", 10, inc_ref)):
        s.section(title, 7)
        s.header(["Nº", "Fecha", "Categoría", "Cuenta", "Descripción", "Monto", "% del total del año"])
        top = sorted((t for t in txs if t["kind"] == kind), key=lambda t: -t["amount"])[:limit]
        for i, t in enumerate(top, 1):
            rr = s.row
            s.add([i, _d(t["date"]), t["cat"] or "Sin categoría", t["acc"], t["description"] or "", t["amount"],
                   f'=IF({tot_ref}=0,"",F{rr}/{tot_ref})'], {2: D, 6: M, 7: P}, band=i % 2 == 0)
        if not top:
            s.add(["", "Sin movimientos"])
        s.gap()
    s.finish()

    # ================= Movimientos
    s = _Sheet(sheets["Movimientos"], st, f"Movimientos {year}", f"01/01/{year} al {date.fromisoformat(y2):%d/%m/%Y}")
    s.row = 5
    heads = ["Fecha", "Mes", "Tipo", "Categoría", "Grupo", "Cuenta", "Cuenta destino", "Ingreso", "Gasto",
             "Transferencia", "Descripción", "Etiquetas"]
    hr = s.header(heads)
    for i, t in enumerate(txs):
        d = _d(t["date"])
        amount = {"income": 8, "expense": 9, "transfer": 10}[t["kind"]]
        vals = [d, MESES[d.month - 1].capitalize() if d else "", KIND_LABELS.get(t["kind"], t["kind"]), t["cat"],
                BUCKETS.get(t["bucket"], "") if t["kind"] == "expense" else "", t["acc"], t["to_acc"], "", "", "",
                t["description"] or "", t["tags"] or ""]
        vals[amount - 1] = t["amount"]
        s.add(vals, {1: D, 8: M, 9: M, 10: M}, band=i % 2 == 1)
    if txs:
        last = s.row - 1
        ws = sheets["Movimientos"]
        ws.cell(3, 7, "Total de filas visibles").font = st["total_font"]
        for c in (8, 9, 10):
            cell = ws.cell(3, c, f"=SUBTOTAL(109,{_col(c)}{hr + 1}:{_col(c)}{last})")
            cell.number_format, cell.font, cell.fill = M, st["total_font"], st["total_fill"]
        ws.auto_filter.ref = f"A{hr}:{_col(len(heads))}{last}"
    sheets["Movimientos"].freeze_panes = f"A{hr + 1}"
    s.finish()

    # ================= Metas
    s = _Sheet(sheets["Metas"], st, "Metas de ahorro")
    hr = s.header(["Meta", "Objetivo", "Ahorrado", "Falta", "Avance", "Fecha límite", "Meses restantes",
                   "Aporte mensual necesario", "Notas"])
    goals = book.all("goals")
    first = s.row
    for i, g in enumerate(goals):
        r = s.row
        dl = _d(g["deadline"])
        months = max((dl.year - today.year) * 12 + dl.month - today.month, 0) if dl else ""
        s.add([g["name"], g["target"], g["saved"], f"=MAX(B{r}-C{r},0)", f'=IF(B{r}=0,"",MIN(C{r}/B{r},1))', dl, months,
               f'=IF(OR(G{r}="",D{r}=0),"",D{r}/MAX(G{r},1))', g["notes"] or ""],
              {2: M, 3: M, 4: M, 5: P, 6: D, 7: N, 8: M}, band=i % 2 == 1)
    if goals:
        last = s.row - 1
        s.total(["TOTAL", f"=SUM(B{first}:B{last})", f"=SUM(C{first}:C{last})", f"=SUM(D{first}:D{last})",
                 f'=IF(B{s.row}=0,"",MIN(C{s.row}/B{s.row},1))', "", "", f"=SUM(H{first}:H{last})", ""],
                {2: M, 3: M, 4: M, 5: P, 8: M})
    else:
        s.add(["Sin metas registradas"])
    sheets["Metas"].freeze_panes = f"B{hr + 1}"
    s.finish()

    # ================= Evolución patrimonio
    s = _Sheet(sheets["Evolución patrimonio"], st, "Evolución del patrimonio")
    hr = s.header(["Día", "Cuentas", "Activos", "Pasivos", "Patrimonio neto", "Variación", "Variación %"])
    first = s.row
    snaps = q("SELECT * FROM snapshots ORDER BY day").fetchall()
    for i, r in enumerate(snaps):
        rr = s.row
        s.add([_d(r["day"]), r["cash"], r["assets"], r["liabilities"], f"=B{rr}+C{rr}-D{rr}",
               f"=E{rr}-E{rr - 1}" if i else "", f'=IF(E{rr - 1}=0,"",F{rr}/E{rr - 1})' if i else ""],
              {1: D, 2: M, 3: M, 4: M, 5: M, 6: M, 7: P}, band=i % 2 == 1)
    if len(snaps) >= 2:
        lc = LineChart()
        lc.title, lc.style, lc.height, lc.width = "Patrimonio neto", 12, 9, 18
        lc.add_data(Reference(sheets["Evolución patrimonio"], min_col=5, min_row=hr, max_row=s.row - 1), titles_from_data=True)
        lc.set_categories(Reference(sheets["Evolución patrimonio"], min_col=1, min_row=first, max_row=s.row - 1))
        lc.series[0].graphicalProperties.line.solidFill = GOLD
        lc.legend = None
        sheets["Evolución patrimonio"].add_chart(lc, "I4")
    sheets["Evolución patrimonio"].freeze_panes = f"B{hr + 1}"
    s.finish(14)

    # ================= Portada (al final para poder referenciar los totales)
    ws = sheets["Portada"]
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = BLACK
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 30
    ws["A1"], ws["A1"].font = "ARK NEXUS", Font(name="Calibri", size=26, bold=True, color=GOLD)
    ws["A2"], ws["A2"].font = "Reporte financiero", Font(name="Calibri", size=14, color=BLACK)
    ws.row_dimensions[1].height = 36
    info = [("Perfil", book.name), ("Año", year), ("Fecha de corte", cutoff),
            ("Generado", datetime.now().strftime("%d/%m/%Y %H:%M")), ("Moneda", book.symbol)]
    r = 4
    for k, v in info:
        ws.cell(r, 1, k).font = Font(name="Calibri", bold=True, color=GREY)
        c = ws.cell(r, 2, v)
        c.alignment = Alignment(horizontal="left")
        if isinstance(v, date):
            c.number_format = D
        r += 1
    r += 1
    for i, h in enumerate(["Cifras clave", "Valor"], 1):
        c = ws.cell(r, i, h)
        c.font, c.fill = st["head_font"], st["head_fill"]
    r += 1
    n_active = sum(1 for a, *_ in balances if not a["archived"])
    kpis = [("Total activos", f"={tot_a_ref}", M), ("Total pasivos", f"={tot_p_ref}", M),
            ("Patrimonio neto", f"={net_ref}", M), (f"Ingresos {year}", f"={inc_ref}", M),
            (f"Gastos {year}", f"={exp_ref}", M), (f"Ahorro neto {year}", f"={inc_ref}-{exp_ref}", M),
            (f"Tasa de ahorro {year}", f'=IF({inc_ref}=0,"",({inc_ref}-{exp_ref})/{inc_ref})', P),
            (f"Movimientos {year}", len(txs), N), ("Cuentas activas", n_active, N)]
    for k, f, fmt in kpis:
        ws.cell(r, 1, k).border = st["line"]
        c = ws.cell(r, 2, f)
        c.number_format, c.alignment, c.border = fmt, Alignment(horizontal="right"), st["line"]
        if k == "Patrimonio neto":
            ws.cell(r, 1).font = c.font = Font(name="Calibri", bold=True, size=12)
        r += 1
    r += 1
    c = ws.cell(r, 1, "Hojas")
    c.font, c.fill = st["head_font"], st["head_fill"]
    ws.cell(r, 2).fill = st["head_fill"]
    r += 1
    for name in SHEETS[1:]:
        c = ws.cell(r, 1, name)
        c.hyperlink = f"#'{name}'!A1"
        c.font = Font(name="Calibri", color="9C780A", underline="single")
        r += 1
    wb.active = 0
    return wb


# ------------------------------------------------------------------ guardar
class ReportFileLocked(RuntimeError):
    """El .xlsx está abierto en otro programa (típico en Windows con Excel) y no se puede sobrescribir."""


def export_excel(book, dest_dir, year=None, today=None):
    """Genera el reporte y devuelve la ruta del .xlsx (se sobrescribe el del mismo perfil y año)."""
    year = int(year or (today or date.today()).year)
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / f"{slugify(book.name)}-{year}.xlsx"
    wb = build_workbook(book, year, today)
    try:
        wb.save(path)
    except PermissionError as e:
        raise ReportFileLocked(f"No pude guardar «{path.name}» porque está abierto en otro programa "
                               f"(por ejemplo Excel). Ciérralo y vuelve a intentar.") from e
    return path


def auto_export(book, data_dir):
    """Reporte automático en <carpeta de datos>/Reportes. Nunca lanza errores (se usa al guardar/cerrar)."""
    try:
        return export_excel(book, Path(data_dir) / "Reportes")
    except ReportFileLocked:                      # archivo abierto: se reintentará en el próximo cambio
        return None
    except Exception:  # noqa: BLE001
        from ..config import log_error
        import traceback
        log_error("No se pudo generar el reporte Excel automático:\n" + traceback.format_exc())
        return None
