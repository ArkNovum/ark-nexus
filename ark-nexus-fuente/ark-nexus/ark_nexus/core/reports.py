"""Consultas de resultados y comparaciones (todo SQL sobre el perfil activo)."""
import calendar
from datetime import date, timedelta


def shift_month(y, m, delta):
    idx = y * 12 + (m - 1) + delta
    return idx // 12, idx % 12 + 1


def month_bounds(y, m):
    return f"{y:04d}-{m:02d}-01", f"{y:04d}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"


def pct_change(new, old):
    if not old:
        return None
    return (new - old) / abs(old) * 100


def summary(book, d1, d2):
    r = {"income": 0.0, "expense": 0.0, "count": 0}
    for row in book.conn.execute(
            "SELECT kind, SUM(amount) s, COUNT(*) n FROM transactions WHERE date BETWEEN ? AND ? GROUP BY kind",
            (d1, d2)):
        r["count"] += row["n"]
        if row["kind"] in ("income", "expense"):
            r[row["kind"]] = row["s"] or 0.0
    r["net"] = r["income"] - r["expense"]
    return r


def monthly_series(book, end_y, end_m, months=6):
    sy, sm = shift_month(end_y, end_m, -(months - 1))
    d1, d2 = month_bounds(sy, sm)[0], month_bounds(end_y, end_m)[1]
    data = {}
    for row in book.conn.execute(
            "SELECT substr(date,1,7) ym, kind, SUM(amount) s FROM transactions "
            "WHERE kind IN('income','expense') AND date BETWEEN ? AND ? GROUP BY ym, kind", (d1, d2)):
        data[(row["ym"], row["kind"])] = row["s"]
    out = []
    for i in range(months):
        y, m = shift_month(sy, sm, i)
        ym = f"{y:04d}-{m:02d}"
        out.append({"year": y, "month": m, "income": data.get((ym, "income"), 0.0),
                    "expense": data.get((ym, "expense"), 0.0)})
    return out


def category_breakdown(book, d1, d2, kind="expense"):
    rows = book.conn.execute(
        "SELECT COALESCE(c.name,'Sin categoría') name, COALESCE(c.monthly_budget,0) budget, "
        "SUM(t.amount) total FROM transactions t LEFT JOIN categories c ON c.id=t.category_id "
        "WHERE t.kind=? AND t.date BETWEEN ? AND ? GROUP BY name ORDER BY total DESC", (kind, d1, d2)).fetchall()
    return [dict(name=r["name"], total=r["total"], budget=r["budget"]) for r in rows]


def compare_categories(book, a, b, kind="expense"):
    ca = {r["name"]: r["total"] for r in category_breakdown(book, *a, kind)}
    cb = {r["name"]: r["total"] for r in category_breakdown(book, *b, kind)}
    names = sorted(set(ca) | set(cb), key=lambda n: -(ca.get(n, 0) + cb.get(n, 0)))
    return [dict(name=n, a=ca.get(n, 0.0), b=cb.get(n, 0.0)) for n in names]


def bucket_split(book, d1, d2):
    """Gasto por grupo (necesidad / deseo / ahorro) y porcentaje sobre los ingresos."""
    s = summary(book, d1, d2)
    rows = book.conn.execute(
        "SELECT COALESCE(c.bucket,'') b, SUM(t.amount) total FROM transactions t "
        "LEFT JOIN categories c ON c.id=t.category_id WHERE t.kind='expense' AND t.date BETWEEN ? AND ? "
        "GROUP BY b", (d1, d2)).fetchall()
    amounts = {r["b"]: r["total"] for r in rows}
    income = s["income"]
    out = {"income": income, "unclassified": amounts.get("", 0.0)}
    for k in ("need", "want", "save"):
        v = amounts.get(k, 0.0)
        out[k] = {"amount": v, "pct": (v / income * 100) if income else None}
    return out


def budget_status(book, d1, d2):
    spent = {r["name"]: r["total"] for r in category_breakdown(book, d1, d2, "expense")}
    out = []
    for c in book.list_categories("expense"):
        if c["monthly_budget"] > 0:
            s = spent.get(c["name"], 0.0)
            out.append(dict(id=c["id"], name=c["name"], budget=c["monthly_budget"], spent=s,
                            pct=s / c["monthly_budget"] * 100))
    return out


def net_worth_series(book, limit=24):
    rows = book.conn.execute("SELECT * FROM snapshots ORDER BY day DESC LIMIT ?", (limit,)).fetchall()
    today = date.today().isoformat()
    out = []
    for r in reversed(rows):
        # el dinero de días pasados se recalcula con los movimientos que existen hoy: si borras o editas
        # movimientos, la gráfica se corrige sola (la foto de hoy ya es el total actual)
        cash = r["cash"] if r["day"] >= today else book.cash_at(r["day"])
        out.append(dict(day=r["day"], net=cash + r["assets"] - r["liabilities"]))
    return out


def emergency_months(book, today=None):
    """Cuantos meses de gastos cubre el efectivo/ahorro disponible (promedio de los 3 meses previos)."""
    today = today or date.today()
    liquid = sum(a["balance"] for a in book.list_accounts() if a["type"] in ("cash", "bank", "savings"))
    total = 0.0
    for i in (1, 2, 3):
        y, m = shift_month(today.year, today.month, -i)
        total += summary(book, *month_bounds(y, m))["expense"]
    avg = total / 3
    if avg <= 0:
        avg = summary(book, *month_bounds(today.year, today.month))["expense"]
    return (liquid / avg) if avg > 0 else None


def year_months(book, year):
    out = []
    for m in range(1, 13):
        s = summary(book, *month_bounds(year, m))
        out.append({"month": m, **s})
    return out


def same_day_prev_year(d):
    try:
        return d.replace(year=d.year - 1)
    except ValueError:  # 29 de febrero
        return d.replace(year=d.year - 1, day=28)


def period_pairs(today=None):
    """Periodos predefinidos para comparar: nombre -> (A, B), cada uno (desde, hasta) en ISO."""
    t = today or date.today()
    y, m = t.year, t.month
    py, pm = shift_month(y, m, -1)
    q0 = 3 * ((m - 1) // 3) + 1
    qa = (month_bounds(y, q0)[0], month_bounds(*shift_month(y, q0, 2))[1])
    qy, qm = shift_month(y, q0, -3)
    qb = (month_bounds(qy, qm)[0], month_bounds(*shift_month(qy, qm, 2))[1])
    return {
        "Este mes vs mes anterior": (month_bounds(y, m), month_bounds(py, pm)),
        "Este mes vs mismo mes del año pasado": (month_bounds(y, m), month_bounds(y - 1, m)),
        "Este trimestre vs trimestre anterior": (qa, qb),
        "Este año vs año anterior (hasta hoy)": (
            (f"{y}-01-01", t.isoformat()),
            (f"{y - 1}-01-01", same_day_prev_year(t).isoformat())),
        "Últimos 30 días vs 30 días anteriores": (
            ((t - timedelta(days=29)).isoformat(), t.isoformat()),
            ((t - timedelta(days=59)).isoformat(), (t - timedelta(days=30)).isoformat())),
    }


def liability_reminders(book, today=None, within_days=7):
    """Pagos de pasivos que vencen hoy o en los próximos `within_days` días (según el día de pago del mes).

    Si el día de pago no existe en ese mes (30/31), se usa el último día del mes. Devuelve una lista ordenada
    por fecha con: nombre, fecha, días restantes, cuota (o saldo si no hay cuota) y la cuenta de pago.
    """
    today = today or date.today()
    rows = book.conn.execute(
        "SELECT l.*, a.name AS account_name FROM liabilities l "
        "LEFT JOIN accounts a ON a.id=l.account_id WHERE l.balance > 0 AND l.due_day BETWEEN 1 AND 31").fetchall()
    out = []
    for r in rows:
        due = None
        for delta in (0, 1):          # este mes y, si ya pasó, el siguiente
            y, m = shift_month(today.year, today.month, delta)
            day = min(r["due_day"], calendar.monthrange(y, m)[1])
            cand = date(y, m, day)
            if cand >= today:
                due = cand
                break
        days = (due - today).days
        if days <= within_days:
            amount = r["monthly_payment"] or r["balance"]
            out.append(dict(id=r["id"], name=r["name"], kind=r["kind"], due=due, days=days,
                            amount=amount, account_id=r["account_id"], account=r["account_name"]))
    out.sort(key=lambda x: (x["due"], x["name"].lower()))
    return out
