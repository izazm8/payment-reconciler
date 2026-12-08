"""Turns reconciliation results into the shape the UI needs (one row per payment)."""
from collections import Counter

from app.matching.pipeline import reconcile
from app.models import Invoice, Payment


def reconcile_for_ui(payments: list[Payment], invoices: list[Invoice], use_ai: bool = True) -> dict:
    matches, unmatched = reconcile(payments, invoices, use_ai=use_ai)
    match_by_payment = {m.payment_id: m for m in matches}
    invoices_by_id = {inv.invoice_id.upper(): inv for inv in invoices}

    rows = []
    for p in sorted(payments, key=lambda p: p.payment_date):
        m = match_by_payment.get(p.payment_id)
        matched_invoices = [invoices_by_id[i].model_dump(mode="json") for i in (m.invoice_ids if m else [])]
        if m is None:
            status = "unmatched"
        elif m.needs_review:
            status = "needs_review"
        else:
            status = "auto_accepted"
        rows.append({
            "payment": p.model_dump(mode="json"),
            "match": m.model_dump(mode="json") if m else None,
            "invoices": matched_invoices,
            "status": status,
        })

    counts = Counter(r["status"] for r in rows)
    methods = Counter(r["match"]["method"] for r in rows if r["status"] == "auto_accepted")
    return {
        "summary": {
            "total_payments": len(rows),
            "auto_accepted": counts["auto_accepted"],
            "needs_review": counts["needs_review"],
            "unmatched": counts["unmatched"],
            "auto_by_rules": methods["rule"],
            "auto_by_ai": methods["ai"],
        },
        "rows": rows,
    }
