"""Score the matcher against the answer key: rules only vs rules + AI.

Run from the project folder:
    python backend/scripts/generate_data.py     # once, creates the data + answer key
    python backend/scripts/run_evals.py         # rules + AI  (uses the LLM; answers are cached)
    python backend/scripts/run_evals.py --rules-only

Writes evals/report.md and prints a summary.
"""
import argparse
import csv
import os
import sys
from collections import defaultdict

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(BACKEND)
sys.path.insert(0, BACKEND)

from dotenv import load_dotenv  # noqa: E402

from app.loaders import load_invoices, load_payments  # noqa: E402
from app.matching.pipeline import reconcile  # noqa: E402

load_dotenv(os.path.join(BACKEND, ".env"))
# Cache AI answers so re-running evals doesn't spend the free-tier token budget again
os.environ.setdefault("LLM_CACHE_FILE", os.path.join(ROOT, "evals", ".llm_cache.json"))


def load_expected():
    with open(os.path.join(ROOT, "evals", "expected.csv"), newline="") as f:
        return {row["payment_id"]: row for row in csv.DictReader(f)}


def judge(exp, match):
    """Return (correct, auto_accepted_wrong)."""
    reviewed = match is None or match.needs_review   # unmatched = a human must handle it
    if exp["expected_type"] == "review":
        correct = reviewed
    else:
        want_ids = set(filter(None, exp["expected_invoice_ids"].split(";")))
        correct = (match is not None and set(match.invoice_ids) == want_ids
                   and match.match_type == exp["expected_type"])
    return correct, (not correct and not reviewed)


def run(use_ai):
    invoices = load_invoices(os.path.join(ROOT, "data", "invoices.csv"))
    payments = load_payments(os.path.join(ROOT, "data", "payments.csv"))
    expected = load_expected()

    matches, _ = reconcile(payments, invoices, use_ai=use_ai)
    by_payment = {m.payment_id: m for m in matches}

    rows = []
    for pid, exp in sorted(expected.items()):
        m = by_payment.get(pid)
        correct, dangerous = judge(exp, m)
        rows.append({
            "payment_id": pid, "category": exp["category"], "correct": correct, "dangerous": dangerous,
            "expected": f'{exp["expected_invoice_ids"] or "-"} ({exp["expected_type"]})',
            "got": (f'{";".join(m.invoice_ids) or "-"} ({m.match_type}, {m.confidence}, {m.method}'
                    f'{", review" if m.needs_review else ""})') if m else "unmatched",
            "reason": m.reason if m else "",
        })
    return rows


def summary(rows):
    n = len(rows)
    correct = sum(r["correct"] for r in rows)
    dangerous = sum(r["dangerous"] for r in rows)
    reviewed = sum("review" in r["got"] or r["got"] == "unmatched" for r in rows)
    automated_ok = sum(r["correct"] and "review" not in r["got"] and r["got"] != "unmatched" for r in rows)
    return {
        "Correct": f"{correct}/{n} ({correct / n:.0%})",
        "Auto-accepted but WRONG": f"{dangerous}",
        "Sent to human review": f"{reviewed}/{n} ({reviewed / n:.0%})",
        "Fully automated and correct": f"{automated_ok}/{n} ({automated_ok / n:.0%})",
    }


def by_category(rows):
    stats = defaultdict(lambda: [0, 0])
    for r in rows:
        stats[r["category"]][0] += r["correct"]
        stats[r["category"]][1] += 1
    return stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rules-only", action="store_true", help="skip the AI (free, instant)")
    args = parser.parse_args()

    results = {"Rules only": run(use_ai=False)}
    if not args.rules_only:
        print("Running rules + AI (cached answers are reused)...")
        results["Rules + AI"] = run(use_ai=True)

    lines = ["# Eval report", "", "| Metric | " + " | ".join(results) + " |",
             "|---|" + "---|" * len(results)]
    sums = {name: summary(rows) for name, rows in results.items()}
    for metric in next(iter(sums.values())):
        lines.append(f"| {metric} | " + " | ".join(s[metric] for s in sums.values()) + " |")

    lines += ["", "## By category", "", "| Category | " + " | ".join(results) + " |",
              "|---|" + "---|" * len(results)]
    cats = {name: by_category(rows) for name, rows in results.items()}
    for cat in sorted(next(iter(cats.values()))):
        lines.append(f"| {cat} | " + " | ".join(f"{c[cat][0]}/{c[cat][1]}" for c in cats.values()) + " |")

    final_name, final_rows = list(results.items())[-1]
    failures = [r for r in final_rows if not r["correct"]]
    lines += ["", f"## Mistakes ({final_name})", ""]
    if failures:
        lines += ["| Payment | Category | Expected | Got | Reason |", "|---|---|---|---|---|"]
        for r in failures:
            flag = " ⚠️" if r["dangerous"] else ""
            lines.append(f'| {r["payment_id"]}{flag} | {r["category"]} | {r["expected"]} | {r["got"]} | {r["reason"]} |')
        lines += ["", "⚠️ = accepted automatically but wrong (the most important kind of mistake)."]
    else:
        lines.append("None.")

    report = "\n".join(lines) + "\n"
    with open(os.path.join(ROOT, "evals", "report.md"), "w") as f:
        f.write(report)
    print(report)
    print("Saved to evals/report.md")


if __name__ == "__main__":
    main()
