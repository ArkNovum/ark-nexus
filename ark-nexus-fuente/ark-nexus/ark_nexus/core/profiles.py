"""Perfiles = archivos .nexus.db dentro de la carpeta de datos elegida por el usuario."""
import re
import shutil
import sqlite3
import unicodedata
import os
import io
import secrets
import tempfile
import zipfile
from hashlib import scrypt
from pathlib import Path
from urllib.parse import quote

from .db import Book
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SUFFIX = ".nexus.db"


_WINDOWS_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
                     *(f"lpt{i}" for i in range(1, 10))}


def slugify(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    if not s or s in _WINDOWS_RESERVED:      # «con.nexus.db» es un dispositivo reservado en Windows
        s = "perfil-" + s if s else "perfil"
    return s


def list_profiles(data_dir):
    """[(nombre, ruta)] de todos los perfiles de la carpeta."""
    out = []
    d = Path(data_dir)
    if not d.is_dir():
        return out
    for p in sorted(d.glob("*" + SUFFIX)):
        if p.is_symlink():
            continue
        try:
            try:
                os.chmod(p, 0o600)
            except OSError:
                pass
            conn = sqlite3.connect(p)
            r = conn.execute("SELECT value FROM meta WHERE key='name'").fetchone()
            conn.close()
            out.append((r[0] if r else p.name[:-len(SUFFIX)], p))
        except sqlite3.Error:
            continue
    return out


def create_profile(data_dir, name, symbol="$", decimals=0, seed=True, report_info=None):
    d = Path(data_dir)
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    base = slugify(name)
    path, i = d / (base + SUFFIX), 2
    while path.exists():
        path = d / f"{base}-{i}{SUFFIX}"
        i += 1
    book = Book(path)
    book.set_meta("name", name.strip() or "Perfil")
    book.set_meta("currency_symbol", symbol)
    book.set_meta("decimals", decimals)
    for key in ("legal_name", "id_number", "taxpayer_type", "tax_responsibility",
                "municipality", "ciiu", "accounting_group", "report_target"):
        value = str((report_info or {}).get(key, "") or "").strip()
        book.set_meta("report_" + key, value[:200])
    if seed:
        book.seed_defaults()
    book.close()
    os.chmod(path, 0o600)
    return path


def rename_profile(path, new_name):
    b = Book(path)
    b.set_meta("name", new_name.strip())
    b.close()


def backup_profile(path, dest_dir):
    """Copia consistente del perfil (usa la API de respaldo de SQLite)."""
    from datetime import datetime
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    dest = dest_dir / f"{Path(path).name[:-len(SUFFIX)]}-{datetime.now():%Y%m%d-%H%M%S}{SUFFIX}"
    fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    os.close(fd)
    src = dst = None
    try:
        src = sqlite3.connect(path)
        dst = sqlite3.connect(dest)
        src.backup(dst)
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    finally:
        if dst is not None:
            dst.close()
        if src is not None:
            src.close()
    os.chmod(dest, 0o600)
    return dest


def auto_backup_profile(path, dest_dir, keep=10):
    """Crea como máximo una copia diaria del perfil y conserva las más recientes."""
    from datetime import datetime
    path, dest_dir = Path(path), Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(dest_dir, 0o700)
    except OSError:
        pass
    prefix = path.name[:-len(SUFFIX)]
    copies = sorted(dest_dir.glob(prefix + "-*-*.nexus.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    today = datetime.now().date()
    if copies and datetime.fromtimestamp(copies[0].stat().st_mtime).date() == today:
        return None
    created = backup_profile(path, dest_dir)
    copies = sorted(dest_dir.glob(prefix + "-*-*.nexus.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in copies[max(1, int(keep)):]:
        try:
            stale.unlink()
        except OSError:
            pass
    return created


def restore_profile_backup(path, dest_dir):
    """Valida una copia SQLite y la restaura como perfil nuevo, sin sobrescribir perfiles."""
    source = Path(path)
    conn = sqlite3.connect(f"file:{quote(source.resolve().as_posix())}?mode=ro", uri=True)
    try:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("La copia no pasó la verificación de integridad.")
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='meta'").fetchone():
            raise ValueError("El archivo no es un perfil de ARK NEXUS.")
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"accounts", "transactions"} <= tables:
            raise ValueError("Al perfil le faltan tablas necesarias para restaurarlo.")
        row = conn.execute("SELECT value FROM meta WHERE key='name'").fetchone()
        display_name = row[0] if row else "perfil-restaurado"
        dest_dir = Path(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        base = slugify(display_name)
        dest, i = dest_dir / (base + SUFFIX), 2
        while dest.exists():
            dest = dest_dir / f"{base}-{i}{SUFFIX}"
            i += 1
        target = sqlite3.connect(dest)
        try:
            conn.backup(target)
        finally:
            target.close()
    finally:
        conn.close()
    os.chmod(dest, 0o600)
    return dest


def backup_profile_encrypted(path, dest_dir, passphrase):
    """Crea un respaldo cifrado AES-GCM del perfil."""
    from datetime import datetime

    if len(passphrase or "") < 10:
        raise ValueError("La frase secreta debe tener al menos 10 caracteres.")
    src_path = Path(path)
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = dest_dir / f"ark-nexus-backup-{stamp}.nexus.enc"

    fd, temp_name = tempfile.mkstemp(prefix=".ark-nexus-", suffix=".db", dir=dest_dir)
    os.close(fd)
    os.chmod(temp_name, 0o600)
    src = sqlite3.connect(src_path)
    snapshot = sqlite3.connect(temp_name)
    try:
        src.backup(snapshot)
        snapshot.close()
        snapshot = None
        db_bytes = Path(temp_name).read_bytes()
    finally:
        if snapshot is not None:
            snapshot.close()
        src.close()
        Path(temp_name).unlink(missing_ok=True)

    bundle = io.BytesIO()
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("profile.nexus.db", db_bytes)
        memory = src_path.with_suffix(".chat.json")
        if memory.is_file():
            zf.write(memory, "assistant.chat.json")

    header = b"ARKNEXUS1"
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    key = scrypt(passphrase.encode("utf-8"), salt=salt, n=2**15, r=8, p=1,
                 maxmem=64 * 1024 * 1024, dklen=32)
    payload = header + salt + nonce + AESGCM(key).encrypt(nonce, bundle.getvalue(), header)
    fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    return dest


def restore_encrypted_backup(path, dest_dir, passphrase):
    """Descifra y valida un respaldo en un perfil nuevo sin sobrescribir datos."""
    raw = Path(path).read_bytes()
    header = b"ARKNEXUS1"
    if len(raw) < len(header) + 28 + 16 or not raw.startswith(header):
        raise ValueError("El archivo no parece un respaldo cifrado de ARK NEXUS.")
    offset = len(header)
    salt, nonce = raw[offset:offset + 16], raw[offset + 16:offset + 28]
    key = scrypt(passphrase.encode("utf-8"), salt=salt, n=2**15, r=8, p=1,
                 maxmem=64 * 1024 * 1024, dklen=32)
    try:
        plain = AESGCM(key).decrypt(nonce, raw[offset + 28:], header)
    except Exception as exc:
        raise ValueError("La frase secreta no coincide o el respaldo está dañado.") from exc

    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    with zipfile.ZipFile(io.BytesIO(plain)) as zf:
        members = zf.namelist()
        names = set(members)
        if len(names) != len(members) or not names <= {"profile.nexus.db", "assistant.chat.json"} or "profile.nexus.db" not in names:
            raise ValueError("El contenido del respaldo no es válido.")
        db_bytes = zf.read("profile.nexus.db")
        if len(db_bytes) > 1024 * 1024 * 1024:
            raise ValueError("La base del respaldo supera el tamaño permitido.")
        fd, temp_name = tempfile.mkstemp(prefix=".ark-restore-", suffix=".db", dir=dest_dir)
        os.close(fd)
        os.chmod(temp_name, 0o600)
        try:
            Path(temp_name).write_bytes(db_bytes)
            check = sqlite3.connect(temp_name)
            try:
                if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("La base de datos del respaldo no pasó la verificación.")
                row = check.execute("SELECT value FROM meta WHERE key='name'").fetchone()
                display_name = row[0] if row else "perfil-restaurado"
            finally:
                check.close()
        finally:
            Path(temp_name).unlink(missing_ok=True)
        base = slugify(display_name)
        dest = dest_dir / f"{base}{SUFFIX}"
        i = 2
        while dest.exists():
            dest = dest_dir / f"{base}-{i}{SUFFIX}"
            i += 1
        fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(db_bytes)
        if "assistant.chat.json" in names:
            chat_path = dest.with_suffix(".chat.json")
            fd = os.open(chat_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(zf.read("assistant.chat.json"))
    return dest


def delete_profile(path):
    Path(path).unlink(missing_ok=True)


def copy_profiles(src_dir, dst_dir):
    dst_dir = Path(dst_dir)
    dst_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    for _, p in list_profiles(src_dir):
        target = dst_dir / p.name
        fd, tmp_name = tempfile.mkstemp(prefix=".ark-copy-", dir=dst_dir)
        os.close(fd)
        try:
            shutil.copyfile(p, tmp_name)
            os.chmod(tmp_name, 0o600)
            os.replace(tmp_name, target)
        finally:
            Path(tmp_name).unlink(missing_ok=True)
