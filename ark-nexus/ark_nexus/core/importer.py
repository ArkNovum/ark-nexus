"""Lectura y normalización de extractos CSV y Excel para la interfaz de importación."""
import csv
import math
import re
from datetime import date, datetime
from pathlib import Path


def read_rows(path):
    """Devuelve las filas no vacías de un CSV o de la primera hoja de un libro Excel."""
    path = Path(path)
    if path.suffix.lower() == ".csv":
        raw = path.read_bytes()
        for encoding in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.reader(text.splitlines(), dialect))
    elif path.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            rows = [["" if value is None else value for value in row]
                    for row in wb.active.iter_rows(values_only=True)]
        finally:
            wb.close()
    else:
        raise ValueError("Elige un archivo CSV, XLSX o XLSM.")
    return [row for row in rows if any(str(value).strip() for value in row)]


def parse_date(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text[:10], fmt).date().isoformat()
        except ValueError:
            pass
    return None


def parse_amount(value):
    if isinstance(value, (int, float)):
        amount = float(value)
    else:
        text = re.sub(r"(?i)cop", "", str(value or "").strip()).replace("$", "").replace(" ", "")
        if "," in text and "." in text:
            text = text.replace(".", "").replace(",", ".") if text.rfind(",") > text.rfind(".") else text.replace(",", "")
        elif "," in text:
            tail = text.rsplit(",", 1)[-1]
            text = text.replace(",", ".") if len(tail) in (1, 2) else text.replace(",", "")
        elif text.count(".") > 1:
            text = text.replace(".", "")
        elif "." in text and len(text.rsplit(".", 1)[-1]) == 3:
            text = text.replace(".", "")
        try:
            amount = float(text)
        except ValueError as exc:
            raise ValueError("monto inválido") from exc
    amount = abs(amount)
    if not math.isfinite(amount) or amount <= 0:
        raise ValueError("El monto debe ser mayor que cero")
    return amount
