"""Base de datos de un perfil (un archivo SQLite por perfil)."""
import sqlite3
from datetime import date
from pathlib import Path

SCHEMA_VERSION = 1

ACCOUNT_TYPES = {
    "cash": "Efectivo", "bank": "Cuenta bancaria", "savings": "Ahorros",
    "card": "Tarjeta de crédito", "invest": "Inversión", "other": "Otra",
}
ASSET_KINDS = ["Vehículo", "Inmueble", "Equipos y herramientas", "Inversión",
               "Cuentas por cobrar", "Inventario", "Otro"]
LIABILITY_KINDS = ["Tarjeta de crédito", "Préstamo bancario", "Hipoteca", "Crédito de vehículo",
                   "Deuda personal", "Cuentas por pagar", "Otro"]
BUCKETS = {"need": "Necesidad", "want": "Deseo", "save": "Ahorro", "": "—"}
KIND_LABELS = {"income": "Ingreso", "expense": "Gasto", "transfer": "Transferencia"}

DEFAULT_ACCOUNTS = [("Efectivo", "cash"), ("Cuenta bancaria", "bank")]
DEFAULT_INCOME = ["Salario", "Ventas", "Servicios", "Intereses", "Otros ingresos"]
DEFAULT_EXPENSE = [
    ("Vivienda", "need"), ("Alimentación", "need"), ("Transporte", "need"),
    ("Servicios públicos", "need"), ("Salud", "need"), ("Educación", "need"),
    ("Deudas", "need"), ("Ocio", "want"), ("Ropa", "want"), ("Otros gastos", "want"),
    ("Ahorro e inversión", "save"),
]

SCHEMA = """
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE accounts(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, type TEXT NOT NULL DEFAULT 'cash',
  initial_balance REAL NOT NULL DEFAULT 0, archived INTEGER NOT NULL DEFAULT 0, notes TEXT DEFAULT '');
CREATE TABLE categories(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN('income','expense')),
  monthly_budget REAL NOT NULL DEFAULT 0, bucket TEXT NOT NULL DEFAULT '',
  UNIQUE(name, kind));
CREATE TABLE transactions(
  id INTEGER PRIMARY KEY, date TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN('income','expense','transfer')),
  amount REAL NOT NULL CHECK(amount > 0),
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  to_account_id INTEGER REFERENCES accounts(id),
  category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
  description TEXT DEFAULT '', tags TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX idx_tx_date ON transactions(date);
CREATE TABLE assets(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT DEFAULT 'Otro',
  value REAL NOT NULL DEFAULT 0, acquired_on TEXT, notes TEXT DEFAULT '');
CREATE TABLE liabilities(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT DEFAULT 'Otro',
  balance REAL NOT NULL DEFAULT 0, interest_rate REAL DEFAULT 0,
  monthly_payment REAL DEFAULT 0, due_day INTEGER, notes TEXT DEFAULT '');
CREATE TABLE goals(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, target REAL NOT NULL DEFAULT 0,
  saved REAL NOT NULL DEFAULT 0, deadline TEXT, notes TEXT DEFAULT '');
CREATE TABLE snapshots(
  day TEXT PRIMARY KEY, cash REAL NOT NULL, assets REAL NOT NULL, liabilities REAL NOT NULL);
"""

# Columnas permitidas por tabla (evita inyectar nombres de columna).
COLUMNS = {
    "assets": ("name", "kind", "value", "acquired_on", "notes"),
    "liabilities": ("name", "kind", "balance", "interest_rate", "monthly_payment", "due_day", "notes"),
    "goals": ("name", "target", "saved", "deadline", "notes"),
    "accounts": ("name", "type", "initial_balance", "archived", "notes"),
    "categories": ("name", "kind", "monthly_budget", "bucket"),
    "transactions": ("date", "kind", "amount", "account_id", "to_account_id",
                     "category_id", "description", "tags"),
}
ORDER = {
    "assets": "value DESC", "liabilities": "balance DESC", "goals": "id",
    "accounts": "archived, name COLLATE NOCASE", "categories": "kind DESC, name COLLATE NOCASE",
    "transactions": "date DESC, id DESC",
}

BALANCE_SQL = """
SELECT a.*, a.initial_balance
 + COALESCE((SELECT SUM(amount) FROM transactions t WHERE t.account_id=a.id AND t.kind='income'),0)
 - COALESCE((SELECT SUM(amount) FROM transactions t WHERE t.account_id=a.id AND t.kind IN('expense','transfer')),0)
 + COALESCE((SELECT SUM(amount) FROM transactions t WHERE t.to_account_id=a.id AND t.kind='transfer'),0)
 AS balance
FROM accounts a
"""


class Book:
    """Un perfil contable. Todo se guarda al instante en su archivo .db."""

    def __init__(self, path):
        self.path = Path(path)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self._migrate()

    # ---------- estructura ----------
    def _migrate(self):
        v = self.conn.execute("PRAGMA user_version").fetchone()[0]
        if v == 0:
            self.conn.executescript(SCHEMA)
        # Futuras versiones: if v < 2: ... ALTER TABLE ...; (y subir user_version)
        self.conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        self.conn.commit()

    def close(self):
        self.conn.close()

    # ---------- meta ----------
    def get_meta(self, key, default=None):
        r = self.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default

    def set_meta(self, key, value):
        self.conn.execute("INSERT INTO meta(key,value) VALUES(?,?) "
                          "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))
        self.conn.commit()

    @property
    def name(self):
        return self.get_meta("name", self.path.stem)

    @property
    def symbol(self):
        return self.get_meta("currency_symbol", "$")

    @property
    def decimals(self):
        return int(self.get_meta("decimals", "0"))

    # ---------- CRUD generico ----------
    def insert(self, table, data):
        cols = [c for c in COLUMNS[table] if c in data]
        cur = self.conn.execute(
            f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
            [data[c] for c in cols])
        self.conn.commit()
        return cur.lastrowid

    def update(self, table, rid, data):
        cols = [c for c in COLUMNS[table] if c in data]
        if not cols:
            return
        self.conn.execute(f"UPDATE {table} SET {','.join(c + '=?' for c in cols)} WHERE id=?",
                          [data[c] for c in cols] + [rid])
        self.conn.commit()

    def delete(self, table, rid):
        self.conn.execute(f"DELETE FROM {table} WHERE id=?", (rid,))
        self.conn.commit()

    def get(self, table, rid):
        return self.conn.execute(f"SELECT * FROM {table} WHERE id=?", (rid,)).fetchone()

    def all(self, table):
        return self.conn.execute(f"SELECT * FROM {table} ORDER BY {ORDER[table]}").fetchall()

    # ---------- cuentas ----------
    def list_accounts(self, include_archived=False):
        q = BALANCE_SQL + ("" if include_archived else " WHERE a.archived=0") + \
            " ORDER BY a.archived, a.name COLLATE NOCASE"
        return self.conn.execute(q).fetchall()

    def add_account(self, name, type_="cash", initial_balance=0, notes=""):
        name = name.strip()
        if not name:
            raise ValueError("La cuenta necesita un nombre.")
        try:
            return self.insert("accounts", dict(name=name, type=type_,
                                                initial_balance=initial_balance, notes=notes))
        except sqlite3.IntegrityError:
            raise ValueError(f"Ya existe una cuenta llamada «{name}».")

    def update_account(self, rid, **data):
        try:
            self.update("accounts", rid, data)
        except sqlite3.IntegrityError:
            raise ValueError("Ya existe una cuenta con ese nombre.")

    def delete_account(self, rid):
        n = self.conn.execute("SELECT COUNT(*) FROM transactions WHERE account_id=? OR to_account_id=?",
                              (rid, rid)).fetchone()[0]
        if n:
            raise ValueError("Esta cuenta tiene movimientos. Puedes archivarla en lugar de eliminarla.")
        self.delete("accounts", rid)

    # ---------- categorias ----------
    def list_categories(self, kind=None):
        if kind:
            return self.conn.execute("SELECT * FROM categories WHERE kind=? ORDER BY name COLLATE NOCASE",
                                     (kind,)).fetchall()
        return self.all("categories")

    def add_category(self, name, kind, monthly_budget=0, bucket=""):
        name = name.strip()
        if not name:
            raise ValueError("La categoría necesita un nombre.")
        try:
            return self.insert("categories", dict(name=name, kind=kind,
                                                  monthly_budget=monthly_budget, bucket=bucket))
        except sqlite3.IntegrityError:
            raise ValueError(f"Ya existe la categoría «{name}».")

    def update_category(self, rid, **data):
        try:
            self.update("categories", rid, data)
        except sqlite3.IntegrityError:
            raise ValueError("Ya existe una categoría con ese nombre.")

    # ---------- movimientos ----------
    @staticmethod
    def _validate_tx(d):
        if float(d.get("amount", 0)) <= 0:
            raise ValueError("El monto debe ser mayor que cero.")
        if d.get("kind") == "transfer":
            if not d.get("to_account_id"):
                raise ValueError("Elige la cuenta de destino.")
            if d["to_account_id"] == d["account_id"]:
                raise ValueError("Origen y destino deben ser cuentas distintas.")
            d["category_id"] = None
        else:
            d["to_account_id"] = None

    def add_transaction(self, **d):
        self._validate_tx(d)
        return self.insert("transactions", d)

    def update_transaction(self, rid, **d):
        self._validate_tx(d)
        self.update("transactions", rid, d)

    def list_transactions(self, date_from=None, date_to=None, kind=None, account_id=None,
                          category_id=None, text="", limit=None):
        q = ("SELECT t.*, a.name AS account_name, a2.name AS to_account_name, c.name AS category_name "
             "FROM transactions t JOIN accounts a ON a.id=t.account_id "
             "LEFT JOIN accounts a2 ON a2.id=t.to_account_id "
             "LEFT JOIN categories c ON c.id=t.category_id WHERE 1=1")
        args = []
        if date_from:
            q += " AND t.date>=?"; args.append(date_from)
        if date_to:
            q += " AND t.date<=?"; args.append(date_to)
        if kind:
            q += " AND t.kind=?"; args.append(kind)
        if account_id:
            q += " AND (t.account_id=? OR t.to_account_id=?)"; args += [account_id, account_id]
        if category_id:
            q += " AND t.category_id=?"; args.append(category_id)
        if text:
            q += " AND (t.description LIKE ? OR t.tags LIKE ?)"; args += [f"%{text}%"] * 2
        q += " ORDER BY t.date DESC, t.id DESC"
        if limit:
            q += f" LIMIT {int(limit)}"
        return self.conn.execute(q, args).fetchall()

    # ---------- patrimonio ----------
    def totals(self):
        cash = sum(a["balance"] for a in self.list_accounts())
        assets = self.conn.execute("SELECT COALESCE(SUM(value),0) FROM assets").fetchone()[0]
        liab = self.conn.execute("SELECT COALESCE(SUM(balance),0) FROM liabilities").fetchone()[0]
        return {"cash": cash, "assets": assets, "liabilities": liab, "net": cash + assets - liab}

    def take_snapshot(self):
        t = self.totals()
        self.conn.execute(
            "INSERT INTO snapshots(day,cash,assets,liabilities) VALUES(?,?,?,?) "
            "ON CONFLICT(day) DO UPDATE SET cash=excluded.cash, assets=excluded.assets, "
            "liabilities=excluded.liabilities",
            (date.today().isoformat(), t["cash"], t["assets"], t["liabilities"]))
        self.conn.commit()

    # ---------- semilla ----------
    def seed_defaults(self):
        for n, t in DEFAULT_ACCOUNTS:
            self.add_account(n, t)
        for n in DEFAULT_INCOME:
            self.add_category(n, "income")
        for n, b in DEFAULT_EXPENSE:
            self.add_category(n, "expense", bucket=b)
