import csv


def write_csv(path, headers, rows):
    """CSV con ';' y UTF-8 con BOM: se abre bien en LibreOffice y Excel en español."""
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(headers)
        w.writerows(rows)
