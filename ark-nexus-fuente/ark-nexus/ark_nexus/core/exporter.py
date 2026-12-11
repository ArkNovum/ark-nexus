import csv
import os


def write_csv(path, headers, rows):
    """CSV con ';' y UTF-8 con BOM: se abre bien en LibreOffice y Excel en español."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    if hasattr(os, "fchmod"):
        os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(headers)
        w.writerows(rows)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
