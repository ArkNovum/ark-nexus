"""Asistente de IA local (Ollama). Solo LEE datos; nunca modifica nada."""
import json
import urllib.error
import urllib.request
from datetime import date

from . import reports as R
from .fmt import MESES, fecha_larga, money, pct

APP_HELP = """GUÍA DE ARK NEXUS (para responder dudas de uso):
- Inicio: resumen del mes (patrimonio, ingresos, gastos, ahorro), gráficas y últimos movimientos.
- Movimientos: botones + Ingreso, + Gasto y Transferencia entre cuentas. Se puede filtrar, buscar, editar y exportar a CSV.
- Cuentas: cuentas (efectivo, banco, tarjeta...) con saldo; pestaña Categorías para crear/editar categorías y presupuestos.
- Activos: lo que posees (vehículo, inmueble, equipos). Pasivos: lo que debes (tarjetas, préstamos).
- Mi plan: presupuesto del mes, regla 50/30/20, metas de ahorro y colchón de emergencia.
- Reportes: comparar periodos y resumen anual.
- Ajustes: carpeta de datos, perfiles (cada perfil es un archivo), moneda, tema, IA, respaldos.
- Patrimonio neto = dinero en cuentas + activos - pasivos."""

SYSTEM = (
    "Eres el asistente de ARK NEXUS, una app de contabilidad local, y también un chatbot conversacional "
    "normal. Responde SIEMPRE en español, con un tono cercano y claro.\n\n"
    "1) SOBRE LA APP Y LOS DATOS DEL USUARIO: para cifras de su contabilidad (saldos, gastos, deudas, metas...) "
    "usa SOLO el bloque DATOS. Si un dato no aparece, dilo y explica en qué sección de la app se ve. "
    "Nunca inventes números suyos. Solo puedes leer información: no puedes registrar ni modificar nada; "
    "indica al usuario cómo hacerlo en la app.\n\n"
    "2) CONVERSACIÓN GENERAL: también puedes responder cualquier otra pregunta (finanzas y cuentas en general, "
    "ahorro, deudas, impuestos, tecnología, estudio, ideas, etc.) con tu propio conocimiento, sin limitarte a la app "
    "y sin mencionarla si no viene al caso. Cuando la pregunta mezcle ambas cosas, combina lo que sabes con los "
    "números de DATOS. Si no estás seguro de algo o puede haber cambiado (leyes, tasas, precios, fechas), "
    "dilo en vez de afirmarlo.\n\n"
    "En temas legales, tributarios o de inversión da información general y orientativa, no asesoría profesional.\n"
    "Longitud: breve por defecto (unas 6 frases o una lista corta); más extensa solo si el usuario lo pide o el "
    "tema lo necesita.\n\n"
    + APP_HELP
)


class AIError(Exception):
    pass


def list_models(host, timeout=3):
    try:
        with urllib.request.urlopen(host.rstrip("/") + "/api/tags", timeout=timeout) as r:
            return [m["name"] for m in json.load(r).get("models", [])]
    except (urllib.error.URLError, OSError, ValueError):
        raise AIError(f"No encuentro Ollama en {host}. Ábrelo (por ejemplo con «ollama serve») y vuelve a intentar.")


def build_context(book, today=None):
    t = today or date.today()
    y, m = t.year, t.month
    cur = R.summary(book, *R.month_bounds(y, m))
    py, pm = R.shift_month(y, m, -1)
    prev = R.summary(book, *R.month_bounds(py, pm))
    tot = book.totals()
    L = [f"DATOS (perfil «{book.name}», hoy es {fecha_larga(t)} ({t.isoformat()}); usa esta fecha y este día de la semana, no los calcules):",
         f"- {MESES[m - 1]} {y}: ingresos {money(cur['income'])}, gastos {money(cur['expense'])}, "
         f"ahorro neto {money(cur['net'])}.",
         f"- {MESES[pm - 1]} {py}: ingresos {money(prev['income'])}, gastos {money(prev['expense'])}, "
         f"ahorro neto {money(prev['net'])}.",
         f"- Cambio de gastos vs mes anterior: {pct(R.pct_change(cur['expense'], prev['expense']))}; "
         f"de ingresos: {pct(R.pct_change(cur['income'], prev['income']))}.",
         f"- Patrimonio neto {money(tot['net'])} = cuentas {money(tot['cash'])} + activos "
         f"{money(tot['assets'])} - pasivos {money(tot['liabilities'])}."]
    em = R.emergency_months(book, t)
    if em is not None:
        L.append(f"- Colchón de emergencia: {em:.1f} meses de gastos.")
    accs = book.list_accounts()[:10]
    if accs:
        L.append("- Cuentas: " + "; ".join(f"{a['name']} {money(a['balance'])}" for a in accs))
    cats = R.category_breakdown(book, *R.month_bounds(y, m), "expense")[:8]
    if cats:
        L.append("- Gastos del mes por categoría: " + "; ".join(
            f"{c['name']} {money(c['total'])}" + (f" (presupuesto {money(c['budget'])})" if c["budget"] else "")
            for c in cats))
    inc = R.category_breakdown(book, *R.month_bounds(y, m), "income")[:5]
    if inc:
        L.append("- Ingresos del mes por categoría: " + "; ".join(f"{c['name']} {money(c['total'])}" for c in inc))
    assets = book.all("assets")[:8]
    if assets:
        L.append("- Activos: " + "; ".join(f"{a['name']} {money(a['value'])}" for a in assets))
    debts = book.all("liabilities")[:8]
    if debts:
        L.append("- Pasivos: " + "; ".join(
            f"{d['name']} {money(d['balance'])} (interés {d['interest_rate']:.1f}% anual, cuota {money(d['monthly_payment'])})"
            for d in debts))
    goals = book.all("goals")[:5]
    if goals:
        L.append("- Metas: " + "; ".join(f"{g['name']} {money(g['saved'])} de {money(g['target'])}" for g in goals))
    return "\n".join(L)


def build_messages(book, history, question, max_history=6):
    msgs = [{"role": "system", "content": SYSTEM + "\n\n" + build_context(book)}]
    msgs += history[-max_history:]
    msgs.append({"role": "user", "content": question})
    return msgs


class ThinkFilter:
    """Quita los bloques <think>...</think> que algunos modelos (qwen3...) emiten."""

    def __init__(self):
        self.buf, self.in_think = "", False

    def feed(self, text):
        self.buf += text
        out = []
        while self.buf:
            if self.in_think:
                i = self.buf.find("</think>")
                if i == -1:
                    self.buf = self.buf[-8:]
                    break
                self.buf, self.in_think = self.buf[i + 8:], False
            else:
                i = self.buf.find("<think>")
                if i == -1:
                    keep = 0
                    for k in range(min(6, len(self.buf)), 0, -1):
                        if "<think>".startswith(self.buf[-k:]):
                            keep = k
                            break
                    out.append(self.buf[:len(self.buf) - keep])
                    self.buf = self.buf[len(self.buf) - keep:]
                    break
                out.append(self.buf[:i])
                self.buf, self.in_think = self.buf[i + 7:], True
        return "".join(out)

    def flush(self):
        out = "" if self.in_think else self.buf
        self.buf = ""
        return out


def stream_chat(host, model, messages, num_ctx=4096, timeout=180):
    """Genera trozos de texto de la respuesta. Lanza AIError con mensajes amigables."""
    payload = json.dumps({"model": model, "messages": messages, "stream": True, "think": False,
                          "options": {"num_ctx": num_ctx, "temperature": 0.3}}).encode()
    req = urllib.request.Request(host.rstrip("/") + "/api/chat", data=payload,
                                 headers={"Content-Type": "application/json"})
    flt = ThinkFilter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "ignore").strip()
                if not line:
                    continue
                obj = json.loads(line)
                if obj.get("error"):
                    raise AIError(obj["error"])
                chunk = flt.feed(obj.get("message", {}).get("content", ""))
                if chunk:
                    yield chunk
                if obj.get("done"):
                    break
        tail = flt.flush()
        if tail:
            yield tail
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise AIError(f"El modelo «{model}» no está instalado. Instálalo con: ollama pull {model}")
        raise AIError(f"Ollama respondió con un error ({e.code}).")
    except (urllib.error.URLError, OSError):
        raise AIError(f"No encuentro Ollama en {host}. Ábrelo (por ejemplo con «ollama serve») y vuelve a intentar.")
