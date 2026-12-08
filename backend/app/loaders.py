"""Read invoices and payments from CSV files (used by evals now, and file upload later)."""
import csv
from typing import IO

from app.models import Invoice, Payment


def _rows(source: str | IO) -> list[dict]:
    if isinstance(source, str):
        with open(source, newline="") as f:
            return list(csv.DictReader(f))
    return list(csv.DictReader(source))


def load_invoices(source: str | IO) -> list[Invoice]:
    return [Invoice(**{k: v for k, v in row.items() if v != ""}) for row in _rows(source)]


def load_payments(source: str | IO) -> list[Payment]:
    payments = []
    for row in _rows(source):
        row = {k: v for k, v in row.items() if v != "" or k == "reference"}  # blank fee -> None
        payments.append(Payment(**row))
    return payments
