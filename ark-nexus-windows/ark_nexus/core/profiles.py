"""Perfiles = archivos .nexus.db dentro de la carpeta de datos elegida por el usuario."""
import re
import shutil
import sqlite3
import unicodedata
from pathlib import Path

from .db import Book

SUFFIX = ".nexus.db"


def slugify(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s or "perfil"


def list_profiles(data_dir):
    """[(nombre, ruta)] de todos los perfiles de la carpeta."""
    out = []
    d = Path(data_dir)
    if not d.is_dir():
        return out
    for p in sorted(d.glob("*" + SUFFIX)):
        try:
            conn = sqlite3.connect(p)
            r = conn.execute("SELECT value FROM meta WHERE key='name'").fetchone()
            conn.close()
            out.append((r[0] if r else p.name[:-len(SUFFIX)], p))
        except sqlite3.Error:
            continue
    return out


def create_profile(data_dir, name, symbol="$", decimals=0, seed=True):
    d = Path(data_dir)
    d.mkdir(parents=True, exist_ok=True)
    base = slugify(name)
    path, i = d / (base + SUFFIX), 2
    while path.exists():
        path = d / f"{base}-{i}{SUFFIX}"
        i += 1
    book = Book(path)
    book.set_meta("name", name.strip() or "Perfil")
    book.set_meta("currency_symbol", symbol)
    book.set_meta("decimals", decimals)
    if seed:
        book.seed_defaults()
    book.close()
    return path


def rename_profile(path, new_name):
    b = Book(path)
    b.set_meta("name", new_name.strip())
    b.close()


def backup_profile(path, dest_dir):
    """Copia consistente del perfil (usa la API de respaldo de SQLite)."""
    from datetime import datetime
    dest = Path(dest_dir) / f"{Path(path).name[:-len(SUFFIX)]}-{datetime.now():%Y%m%d-%H%M%S}{SUFFIX}"
    src = sqlite3.connect(path)
    dst = sqlite3.connect(dest)
    src.backup(dst)
    dst.close()
    src.close()
    return dest


def delete_profile(path):
    Path(path).unlink(missing_ok=True)


def copy_profiles(src_dir, dst_dir):
    Path(dst_dir).mkdir(parents=True, exist_ok=True)
    for _, p in list_profiles(src_dir):
        shutil.copy2(p, Path(dst_dir) / p.name)
