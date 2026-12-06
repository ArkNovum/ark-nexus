import tempfile
import unittest
import sqlite3
from datetime import date
from pathlib import Path

from ark_nexus.core import ai, profiles, reports as R
from ark_nexus.core.db import Book
from ark_nexus.core.fmt import MoneyFormat, set_money_format
from ark_nexus.core.importer import parse_amount, parse_date, read_rows


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        set_money_format("$", 0)
        self.path = profiles.create_profile(self.tmp.name, "Personal", "$", 0)
        self.b = Book(self.path)
        self.cash = [a for a in self.b.list_accounts() if a["name"] == "Efectivo"][0]["id"]
        self.bank = [a for a in self.b.list_accounts() if a["name"] == "Cuenta bancaria"][0]["id"]
        self.sal = [c for c in self.b.list_categories("income") if c["name"] == "Salario"][0]["id"]
        self.food = [c for c in self.b.list_categories("expense") if c["name"] == "Alimentación"][0]["id"]

    def tearDown(self):
        self.b.close()
        self.tmp.cleanup()

    def test_money_format(self):
        self.assertEqual(MoneyFormat("$", 0)(1234567), "$ 1.234.567")
        self.assertEqual(MoneyFormat("€", 2)(-1234.5), "\u2212€ 1.234,50")

    def test_balances_and_transfer(self):
        self.b.add_transaction(date="2026-12-01", kind="income", amount=1000, account_id=self.bank, category_id=self.sal)
        self.b.add_transaction(date="2026-12-02", kind="expense", amount=200, account_id=self.bank, category_id=self.food)
        self.b.add_transaction(date="2026-12-02", kind="transfer", amount=300, account_id=self.bank, to_account_id=self.cash)
        bal = {a["name"]: a["balance"] for a in self.b.list_accounts()}
        self.assertEqual(bal["Cuenta bancaria"], 500)
        self.assertEqual(bal["Efectivo"], 300)
        self.assertEqual(self.b.totals()["net"], 800)

    def test_validation(self):
        with self.assertRaises(ValueError):
            self.b.add_transaction(date="2026-12-01", kind="expense", amount=0, account_id=self.cash)
        with self.assertRaises(ValueError):
            self.b.add_transaction(date="2026-12-01", kind="transfer", amount=5, account_id=self.cash, to_account_id=self.cash)
        with self.assertRaises(ValueError):
            self.b.add_account("Efectivo")

    def test_account_delete_rules(self):
        self.b.add_transaction(date="2026-12-01", kind="expense", amount=10, account_id=self.cash)
        with self.assertRaises(ValueError):
            self.b.delete_account(self.cash)
        new = self.b.add_account("Vacía")
        self.b.delete_account(new)

    def test_category_delete_keeps_transactions(self):
        tid = self.b.add_transaction(date="2026-12-01", kind="expense", amount=10, account_id=self.cash, category_id=self.food)
        self.b.delete("categories", self.food)
        self.assertIsNone(self.b.get("transactions", tid)["category_id"])

    def test_reports(self):
        self.b.add_transaction(date="2026-11-10", kind="income", amount=900, account_id=self.bank, category_id=self.sal)
        self.b.add_transaction(date="2026-12-01", kind="income", amount=1000, account_id=self.bank, category_id=self.sal)
        self.b.add_transaction(date="2026-12-02", kind="expense", amount=250, account_id=self.bank, category_id=self.food)
        s = R.summary(self.b, *R.month_bounds(2026, 12))
        self.assertEqual((s["income"], s["expense"], s["net"]), (1000, 250, 750))
        series = R.monthly_series(self.b, 2026, 12, 3)
        self.assertEqual([x["month"] for x in series], [10, 11, 12])
        self.assertEqual(series[1]["income"], 900)
        self.assertEqual(R.pct_change(1000, 900), (100 / 900) * 100)
        self.assertIsNone(R.pct_change(5, 0))
        split = R.bucket_split(self.b, *R.month_bounds(2026, 12))
        self.assertEqual(split["need"]["amount"], 250)
        self.assertAlmostEqual(split["need"]["pct"], 25.0)
        self.assertEqual(R.shift_month(2026, 1, -1), (2025, 12))
        pairs = R.period_pairs(date(2026, 12, 2))
        self.assertEqual(len(pairs), 5)
        self.assertEqual(pairs["Este mes vs mes anterior"][1], ("2026-11-01", "2026-11-30"))
        self.assertEqual(R.same_day_prev_year(date(2024, 2, 29)), date(2023, 2, 28))

    def test_budget_and_snapshot(self):
        self.b.update_category(self.food, monthly_budget=500)
        self.b.add_transaction(date="2026-12-02", kind="expense", amount=250, account_id=self.cash, category_id=self.food)
        st = R.budget_status(self.b, *R.month_bounds(2026, 12))
        self.assertEqual(st[0]["pct"], 50)
        self.b.take_snapshot()
        self.b.take_snapshot()
        self.assertEqual(len(R.net_worth_series(self.b)), 1)

    def test_ai_context_and_filter(self):
        self.b.add_transaction(date=date.today().isoformat(), kind="expense", amount=50, account_id=self.cash, category_id=self.food)
        ctx = ai.build_context(self.b)
        self.assertIn("Alimentación", ctx)
        msgs = ai.build_messages(self.b, [], "hola")
        self.assertEqual(msgs[-1]["content"], "hola")
        f = ai.ThinkFilter()
        out = "".join(f.feed(x) for x in ["<thi", "nk>razono</th", "ink>Hola ", "mundo"]) + f.flush()
        self.assertEqual(out, "Hola mundo")
        f2 = ai.ThinkFilter()
        self.assertEqual(f2.feed("sin etiquetas") + f2.flush(), "sin etiquetas")

    def test_profiles(self):
        p2 = profiles.create_profile(self.tmp.name, "Empresa ARK NOVUM", "US$", 2)
        names = [n for n, _ in profiles.list_profiles(self.tmp.name)]
        self.assertIn("Empresa ARK NOVUM", names)
        dest = Path(self.tmp.name) / "bk"
        dest.mkdir()
        bk = profiles.backup_profile(p2, dest)
        self.assertTrue(bk.exists())
        self.assertEqual(profiles.slugify("Ñandú & Cía"), "nandu-cia")


if __name__ == "__main__":
    unittest.main()


class ExcelReportTests(unittest.TestCase):
    """El reporte Excel debe cuadrar con los totales de la base de datos."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        set_money_format("$", 0)
        self.path = profiles.create_profile(self.tmp.name, "Personal", "$", 0)
        self.b = Book(self.path)
        acc = {a["name"]: a["id"] for a in self.b.list_accounts()}
        inc = {c["name"]: c["id"] for c in self.b.list_categories("income")}
        exp = {c["name"]: c["id"] for c in self.b.list_categories("expense")}
        self.b.update_account(acc["Efectivo"], initial_balance=100000)
        self.b.add_transaction(date="2026-01-05", kind="income", amount=3000000, account_id=acc["Cuenta bancaria"],
                               category_id=inc["Salario"], description="Nómina")
        self.b.add_transaction(date="2026-01-10", kind="expense", amount=500000, account_id=acc["Cuenta bancaria"],
                               category_id=exp["Alimentación"])
        self.b.add_transaction(date="2026-01-12", kind="transfer", amount=200000, account_id=acc["Cuenta bancaria"],
                               to_account_id=acc["Efectivo"])
        self.b.insert("assets", dict(name="Moto", kind="Vehículo", value=6500000, acquired_on="2025-03-01"))
        self.b.insert("liabilities", dict(name="Tarjeta", kind="Tarjeta de crédito", balance=800000))

    def tearDown(self):
        self.b.close()
        self.tmp.cleanup()

    def test_hojas_y_totales(self):
        from ark_nexus.core import excel_report as X
        if not X.HAS_OPENPYXL:
            self.skipTest("openpyxl no está instalado")
        out = X.export_excel(self.b, Path(self.tmp.name) / "Reportes", 2026, today=date(2026, 12, 31))
        self.assertTrue(out.exists())
        from openpyxl import load_workbook
        wb = load_workbook(out)
        self.assertEqual(wb.sheetnames, X.SHEETS)
        # movimientos del año con filtros y datos reales
        ws = wb["Movimientos"]
        self.assertEqual(ws.max_row - 5, 3)
        # saldo de cuentas a la fecha de corte = el de la app (todos los movimientos son anteriores al corte)
        balances = X.account_balances_at(self.b, date(2026, 12, 31))
        self.assertAlmostEqual(sum(r[5] for r in balances), self.b.totals()["cash"])
        # sin errores de fórmulas ni celdas con texto de error
        for sheet in wb.worksheets:
            for row in sheet.iter_rows():
                for c in row:
                    self.assertFalse(isinstance(c.value, str) and c.value.startswith("#"), (sheet.title, c.coordinate))

    def test_corte_ignora_movimientos_posteriores(self):
        from ark_nexus.core import excel_report as X
        bal_antes = sum(r[5] for r in X.account_balances_at(self.b, date(2026, 1, 1)))
        self.assertAlmostEqual(bal_antes, 100000)          # solo el saldo inicial; nada se movió aún

    def test_auto_export_no_lanza_errores(self):
        from ark_nexus.core import excel_report as X
        self.assertIsNone(X.auto_export(self.b, "/ruta/que/no/se/puede/crear/\0"))


class AssistantPromptTests(unittest.TestCase):
    def test_prompt_permite_charla_general_y_datos(self):
        self.assertIn("CONVERSACIÓN GENERAL", ai.SYSTEM)
        self.assertIn("bloque DATOS", ai.SYSTEM)
        self.assertIn("GUÍA DE ARK NEXUS", ai.SYSTEM)


class ImporterTests(unittest.TestCase):
    def test_normaliza_montos_y_fechas_locales(self):
        self.assertEqual(parse_amount("$ 1.234.567,50"), 1234567.5)
        self.assertEqual(parse_amount("1.234"), 1234.0)
        self.assertEqual(parse_amount("-COP 1,200"), 1200.0)
        self.assertEqual(parse_date("06/12/2026"), "2026-12-06")
        self.assertEqual(parse_date(date(2026, 12, 6)), "2026-12-06")
        with self.assertRaises(ValueError):
            parse_amount("no es un monto")

    def test_lee_csv_con_delimitador_punto_y_coma(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "extracto.csv"
            path.write_text("Fecha;Detalle;Monto\n06/12/2026;Mercado;1.200,50\n", encoding="utf-8")
            self.assertEqual(read_rows(path), [["Fecha", "Detalle", "Monto"],
                                                ["06/12/2026", "Mercado", "1.200,50"]])


class EnhancedProfileTests(unittest.TestCase):
    def test_migracion_desde_esquema_anterior(self):
        with tempfile.TemporaryDirectory() as td:
            path = profiles.create_profile(td, "Migración")
            book = Book(path)
            book.close()
            conn = sqlite3.connect(path)
            conn.executescript("DROP TABLE attachments; DROP TABLE audit_log; PRAGMA user_version=1;")
            conn.close()
            migrated = Book(path)
            tables = {r[0] for r in migrated.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertTrue({"attachments", "audit_log"} <= tables)
            migrated.close()

    def test_adjuntos_historial_backup_y_restauracion(self):
        with tempfile.TemporaryDirectory() as td:
            path = profiles.create_profile(td, "Respaldo")
            book = Book(path)
            account = book.list_accounts()[0]["id"]
            tx_id = book.add_transaction(date="2026-12-06", kind="expense", amount=2500,
                                         account_id=account, description="Compra")
            support = Path(td) / "factura.txt"
            support.write_text("soporte de prueba", encoding="utf-8")
            attachment_id = book.add_attachment(tx_id, support)
            self.assertEqual(book.list_attachments(tx_id)[0]["id"], attachment_id)
            self.assertTrue(any(x["action"] == "soporte agregado" for x in book.recent_audit()))
            backup = profiles.auto_backup_profile(path, Path(td) / "Respaldos")
            self.assertTrue(backup.is_file())
            self.assertIsNone(profiles.auto_backup_profile(path, Path(td) / "Respaldos"))
            book.close()
            restored = profiles.restore_profile_backup(backup, Path(td) / "Restaurado")
            copy = Book(restored)
            self.assertEqual(copy.list_transactions()[0]["description"], "Compra")
            self.assertEqual(copy.list_attachments(tx_id)[0]["filename"], "factura.txt")
            copy.close()
