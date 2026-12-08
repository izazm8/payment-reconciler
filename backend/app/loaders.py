"""Read invoices and payments from CSV files (sample data, evals, and uploads from the UI)."""
import csv
from typing import IO

from pydantic import ValidationError

from app.models import Invoice, Payment


class CsvError(ValueError):
    """A problem in an uploaded CSV, worded so a non-developer can fix the file."""


def _rows(source: str | IO, required: list[str], label: str) -> list[dict]:
    if isinstance(source, str):
        with open(source, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
    else:
        rows = list(csv.DictReader(source))
    if not rows:
        raise CsvError(f"{label}: the file has no rows.")
    missing = [col for col in required if col not in rows[0]]
    if missing:
        raise CsvError(f"{label}: missing column(s): {', '.join(missing)}.")
    return rows


def _build(model, row: dict, row_number: int, label: str):
    try:
        return model(**row)
    except ValidationError as exc:
        first = exc.errors()[0]
        field = ".".join(str(part) for part in first["loc"])
        raise CsvError(f"{label}, row {row_number}: '{field}' {first['msg'].lower()} "
                       f"(value: {row.get(field, '')!r}).") from None


def load_invoices(source: str | IO) -> list[Invoice]:
    required = ["invoice_id", "customer_name", "amount", "issue_date"]
    rows = _rows(source, required, "Invoices file")
    # Row numbers start at 2 because row 1 is the header
    return [_build(Invoice, {k: v for k, v in row.items() if v != ""}, n, "Invoices file")
            for n, row in enumerate(rows, start=2)]


def load_payments(source: str | IO) -> list[Payment]:
    required = ["payment_id", "payer_name", "amount", "payment_date"]
    rows = _rows(source, required, "Payments file")
    payments = []
    for n, row in enumerate(rows, start=2):
        row = {k: v for k, v in row.items() if v != "" or k == "reference"}  # blank fee -> None
        payments.append(_build(Payment, row, n, "Payments file"))
    return payments
