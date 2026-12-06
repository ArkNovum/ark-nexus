"""Sugerencias educativas basadas en cifras locales del perfil activo."""
from datetime import date

from . import reports as R
from .fmt import money


def build_recommendations(book, today=None):
    """Devuelve sugerencias explicables; no escribe ni modifica datos del perfil."""
    today = today or date.today()
    first_year, first_month = R.shift_month(today.year, today.month, -3)
    last_year, last_month = R.shift_month(today.year, today.month, -1)
    start = R.month_bounds(first_year, first_month)[0]
    end = R.month_bounds(last_year, last_month)[1]

    recorded = book.conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT substr(date,1,7)) FROM transactions "
        "WHERE kind IN ('income','expense') AND date BETWEEN ? AND ?",
        (start, end),
    ).fetchone()
    items = []
    if not recorded[0]:
        return [{
            "title": "Empieza con un registro sencillo",
            "detail": ("No hay ingresos o gastos registrados en los últimos tres meses completos. "
                       "Registra algunos movimientos en tu perfil; con más información podrás revisar "
                       "un plan más útil."),
        }]
    if recorded[1] < 2:
        return [{
            "title": "Completa algunos meses de información",
            "detail": ("Solo hay movimientos en uno de los últimos tres meses completos. Para evitar tratar "
                       "un solo mes como si fuera tu situación habitual, registra más meses antes de usar "
                       "promedios para orientar tu plan."),
        }]

    months = R.monthly_series(book, last_year, last_month, 3)
    active_months = recorded[1]
    avg_income = sum(m["income"] for m in months) / active_months
    avg_expense = sum(m["expense"] for m in months) / active_months
    surplus = avg_income - avg_expense

    if avg_income <= 0:
        items.append({
            "title": "Completa tus ingresos",
            "detail": ("No aparecen ingresos en el periodo revisado. Si tienes ingresos regulares o variables, "
                       "regístralos para comparar entradas y gastos antes de fijar una cantidad de ahorro."),
        })
    elif surplus < 0:
        items.append({
            "title": "Revisa el balance mensual",
            "detail": (f"En promedio, los gastos registrados superaron los ingresos en "
                       f"{money(abs(surplus))} al mes durante {active_months} mes(es) con movimientos. "
                       "Revisa primero gastos que puedas ajustar y confirma que los movimientos estén bien clasificados. "
                       "No se propone una cantidad de ahorro mientras este balance siga siendo negativo."),
        })
    else:
        items.append({
            "title": "Define un ahorro que puedas mantener",
            "detail": (f"El promedio registrado deja cerca de {money(surplus)} al mes después de gastos "
                       f"({active_months} mes(es) con movimientos). "
                       f"Si tus obligaciones están cubiertas, podrías evaluar apartar hasta "
                       f"{money(surplus * 0.10)} al mes para una meta. Es solo un punto de partida "
                       "editable, no una obligación ni una garantía."),
        })

    this_start, this_end = R.month_bounds(today.year, today.month)
    over_budget = [s for s in R.budget_status(book, this_start, this_end) if s["pct"] > 100]
    if over_budget:
        names = ", ".join(s["name"] for s in over_budget[:3])
        suffix = " y otras" if len(over_budget) > 3 else ""
        verb = "superaron" if len(over_budget) > 1 else "superó"
        items.append({
            "title": "Comprueba los presupuestos que superaste",
            "detail": (f"Este mes {names}{suffix} {verb} "
                       "el límite registrado. Revisa si hubo un gasto excepcional o si quieres ajustar el presupuesto "
                       "para el próximo mes; la app no cambia esos límites automáticamente."),
        })

    emergency = R.emergency_months(book, today)
    if emergency is not None and emergency < 3:
        items.append({
            "title": "Construye un colchón poco a poco",
            "detail": (f"El efectivo y los ahorros registrados cubren aproximadamente {emergency:.1f} meses "
                       "del gasto promedio usado por la app. Si te resulta posible, puedes crear o ajustar una meta "
                       "de emergencia gradualmente. La referencia de 3 meses es orientativa."),
        })

    debts = [d for d in book.all("liabilities") if d["balance"] > 0]
    if debts:
        items.append({
            "title": "Ten a la vista tus obligaciones",
            "detail": (f"Hay {len(debts)} deuda(s) con saldo registrado. Revisa sus saldos, tasas y fechas de pago "
                       "en Patrimonio para organizar tus prioridades. Esta sugerencia no programa pagos ni recomienda "
                       "nuevos préstamos."),
        })

    if not items:
        items.append({
            "title": "Mantén tu plan al día",
            "detail": ("Los datos revisados no muestran una prioridad clara. Comprueba tus metas y presupuestos "
                       "cuando cambien tus ingresos o gastos."),
        })
    return items
