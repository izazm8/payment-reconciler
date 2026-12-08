"""Generate messy sample invoices and payments, plus the correct answer for every payment.

Run from the project folder:  python backend/scripts/generate_data.py

Writes:
  data/invoices.csv    - what customers owe
  data/payments.csv    - what arrived in the bank / Stripe
  evals/expected.csv   - the correct answer per payment (the "answer key" for evals)

Uses a fixed random seed, so the same files are produced every time.
"""
import csv
import os
import random
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(ROOT, "data")
EVALS_DIR = os.path.join(ROOT, "evals")

rng = random.Random(42)

# Customer name on the invoice -> how it might appear on a bank statement
CUSTOMERS = {
    "Ali Traders Pvt Ltd": "ALI TRDRS",
    "Hamza Textiles": "HAMZA TEXT",
    "Sara Exports LLC": "SARA EXP",
    "Bilal & Sons": "BILAL N SONS",
    "Noor Fabrics": "NOOR FAB",
    "Sheikh Foods Pvt Ltd": "SHK FOODS",
    "Zain Logistics": "ZAIN LOGSTCS",
    "Ayesha Garments": "AYESHA GRMNTS",
    "Crescent Leather Co": "CRESCENT LTHR",
    "Indus Surgical": "INDUS SURG",
    "Lahore Sports Works": "LHR SPORTS WKS",
    "Kashmir Carpets": "KASHMIR CRPTS",
    "Margalla Tech": "MARGALLA TECH SOL",
    "Ravi Steel Mills": "RAVI STL",
    "Faisal Pharma": "FAISAL PHRM",
}
CUSTOMER_NAMES = list(CUSTOMERS)

# Third-party payers: a person paying on behalf of a company
OWNERS = {"Sheikh Foods Pvt Ltd": "Imran Sheikh", "Zain Logistics": "Zain Abbas",
          "Kashmir Carpets": "Farooq Mir"}

invoices: list[dict] = []
payments: list[dict] = []
expected: list[dict] = []
used_amounts: set[float] = set()
_next_inv = [1001]
_next_pay = [1]


# ---- helpers ----------------------------------------------------------------------

def unique_amount(low=200, high=9000) -> float:
    """Amounts are unique so cases don't accidentally collide with each other."""
    while True:
        amount = round(rng.uniform(low, high) / 5) * 5 + rng.choice([0, 0, 0.5, 0.75])
        if amount not in used_amounts:
            used_amounts.add(amount)
            return float(amount)


def rand_date(start=date(2025, 10, 1), days=150) -> date:
    return start + timedelta(days=rng.randint(0, days))


def add_invoice(customer, amount=None, issued=None, currency="USD") -> dict:
    inv = {
        "invoice_id": f"INV-{_next_inv[0]}",
        "customer_name": customer,
        "amount": amount if amount is not None else unique_amount(),
        "currency": currency,
        "issue_date": issued or rand_date(),
    }
    _next_inv[0] += 1
    invoices.append(inv)
    return inv


def add_payment(category, payer, amount, reference, expect_ids, expect_type,
                after=None, source="bank", fee=None, currency="USD", note=""):
    pay_date = (after or date(2026, 1, 1)) + timedelta(days=rng.randint(3, 40))
    pid = f"PAY-{_next_pay[0]:03d}"
    _next_pay[0] += 1
    payments.append({
        "payment_id": pid, "payer_name": payer, "amount": round(amount, 2), "currency": currency,
        "payment_date": pay_date, "reference": reference, "source": source,
        "fee": "" if fee is None else round(fee, 2),
    })
    expected.append({
        "payment_id": pid, "category": category,
        "expected_invoice_ids": ";".join(expect_ids), "expected_type": expect_type, "note": note,
    })


def customer() -> str:
    return rng.choice(CUSTOMER_NAMES)


def ref_style(inv_id: str) -> str:
    """Real people write invoice numbers in many ways."""
    num = inv_id.split("-")[1]
    return rng.choice([f"{inv_id}", f"inv {num}", f"Payment for INV#{num}", f"INV{num} thanks", f"ref: {inv_id}"])


# ---- the cases (55 payments in total) -------------------------------------------------

# 1. Clean: invoice number + exact amount (8)
for _ in range(8):
    inv = add_invoice(customer())
    add_payment("clean", inv["customer_name"], inv["amount"], ref_style(inv["invoice_id"]),
                [inv["invoice_id"]], "full", after=inv["issue_date"])

# 2. Stripe: fee reported, gross matches (4)
for _ in range(4):
    inv = add_invoice(customer())
    fee = round(inv["amount"] * 0.029 + 0.30, 2)
    add_payment("stripe_fee", inv["customer_name"], inv["amount"] - fee, ref_style(inv["invoice_id"]),
                [inv["invoice_id"]], "full", after=inv["issue_date"], source="stripe", fee=fee)

# 3. Bank fee within 3% / $50 (4)
for _ in range(4):
    inv = add_invoice(customer(), amount=unique_amount(1000, 9000))
    shortfall = round(rng.uniform(8, min(inv["amount"] * 0.03, 50)), 2)
    add_payment("bank_fee", inv["customer_name"], inv["amount"] - shortfall, ref_style(inv["invoice_id"]),
                [inv["invoice_id"]], "full", after=inv["issue_date"], note=f"{shortfall} wire fee")

# 4. Fuzzy name on statement, no invoice number (5)
for name in rng.sample(CUSTOMER_NAMES, 5):
    inv = add_invoice(name)
    add_payment("fuzzy_name", CUSTOMERS[name], inv["amount"], rng.choice(["", "payment", "TRF"]),
                [inv["invoice_id"]], "full", after=inv["issue_date"])

# 5. Several invoice numbers, amount = their sum (3; the last one with a bank fee)
for i in range(3):
    name = customer()
    invs = [add_invoice(name, amount=unique_amount(1000, 9000)) for _ in range(rng.choice([2, 3]))]
    total = sum(x["amount"] for x in invs)
    shortfall = 30.0 if i == 2 else 0.0
    ref = ", ".join(x["invoice_id"] for x in invs)
    add_payment("multi_invoice", name, total - shortfall, ref, [x["invoice_id"] for x in invs], "full",
                after=max(x["issue_date"] for x in invs))

# 6. Breakdown written in words (2)
for _ in range(2):
    name = customer()
    a, b = add_invoice(name), add_invoice(name)
    num_a, num_b = a["invoice_id"].split("-")[1], b["invoice_id"].split("-")[1]
    ref = f"{a['amount']:g} for {num_a} and rest for {num_b}"
    add_payment("breakdown_in_words", name, a["amount"] + b["amount"], ref, [a["invoice_id"], b["invoice_id"]],
                "full", after=max(a["issue_date"], b["issue_date"]))

# 7. Partial payment, more than 50% (3)
for _ in range(3):
    inv = add_invoice(customer(), amount=unique_amount(2000, 9000))
    paid = round(inv["amount"] * rng.uniform(0.55, 0.85), 2)
    add_payment("partial", inv["customer_name"], paid, ref_style(inv["invoice_id"]) + " part payment",
                [inv["invoice_id"]], "partial", after=inv["issue_date"])

# 8. Small partial, 50% or less -> human review (2)
for _ in range(2):
    inv = add_invoice(customer(), amount=unique_amount(2000, 9000))
    paid = round(inv["amount"] * rng.uniform(0.2, 0.45), 2)
    add_payment("small_partial", inv["customer_name"], paid, ref_style(inv["invoice_id"]),
                [inv["invoice_id"]], "review", after=inv["issue_date"])

# 9. Typo in the invoice number (3)
for _ in range(3):
    inv = add_invoice(customer())
    num = inv["invoice_id"].split("-")[1]
    wrong = f"INV-{num}{rng.randint(0, 9)}"  # extra digit -> an invoice that doesn't exist
    add_payment("typo_invoice_no", inv["customer_name"], inv["amount"], wrong,
                [inv["invoice_id"]], "full", after=inv["issue_date"], note=f"meant {inv['invoice_id']}")

# 10. Overpayment (3): still the right invoice, but must be reviewed
for _ in range(3):
    inv = add_invoice(customer())
    extra = round(rng.uniform(20, 200), 2)
    add_payment("overpayment", inv["customer_name"], inv["amount"] + extra, ref_style(inv["invoice_id"]),
                [inv["invoice_id"]], "full", after=inv["issue_date"], note=f"overpaid {extra}")

# 11. Same customer, same amount, several open invoices -> oldest, review (3)
for _ in range(3):
    name = customer()
    amount = unique_amount()
    older = add_invoice(name, amount=amount, issued=date(2025, 10, rng.randint(1, 28)))
    add_invoice(name, amount=amount, issued=date(2026, 1, rng.randint(1, 28)))
    add_payment("duplicate_amounts", name, amount, rng.choice(["", "payment"]),
                [older["invoice_id"]], "full", after=date(2026, 2, 1), note="ambiguous; oldest expected, review ok")

# 12. Third-party payer: owner pays from a personal account (3)
for company, owner in OWNERS.items():
    inv = add_invoice(company)
    add_payment("third_party_payer", owner, inv["amount"], f"on behalf of {company.split()[0]} {company.split()[1]}",
                [inv["invoice_id"]], "full", after=inv["issue_date"])

# 13. Different currency: can't verify without an exchange rate -> review (2)
for cur in ["EUR", "GBP"]:
    inv = add_invoice(customer())
    add_payment("currency_mismatch", inv["customer_name"], inv["amount"], ref_style(inv["invoice_id"]),
                [], "review", after=inv["issue_date"], currency=cur, note=f"paid in {cur}, invoice in USD")

# 14. Empty or useless note, exact name, only one invoice fits (3)
for _ in range(3):
    inv = add_invoice(customer())
    add_payment("no_reference", inv["customer_name"], inv["amount"], rng.choice(["", "payment", "monthly"]),
                [inv["invoice_id"]], "full", after=inv["issue_date"])

# 15. Nothing fits: unknown payer, unrelated amount -> review (2)
for payer in ["Global Imports BV", "M. Usman"]:
    add_payment("no_match", payer, unique_amount(150, 400), "", [], "review")

# Distractors: open invoices nobody paid yet (makes the AI's shortlist realistic)
for _ in range(15):
    add_invoice(customer())

# 16. Similar names, different companies: "Ali Traders" vs "Ali Goods" (3)
#     Added after the distractors so the earlier cases (and their cached AI answers) don't change.
traders, goods = "Ali Traders Pvt Ltd", "Ali Goods"
#  a) Both companies have an open invoice for the SAME amount; the statement says "ALI TRDRS"
same = unique_amount(2000, 6000)
t_inv = add_invoice(traders, amount=same, issued=date(2026, 1, 10))
add_invoice(goods, amount=same, issued=date(2026, 1, 12))
add_payment("similar_names", "ALI TRDRS", same, "", [t_inv["invoice_id"]], "full",
            after=date(2026, 2, 1), note="Ali Goods has an invoice with the same amount")
#  b) "ALI GDS" pays Ali Goods' invoice; Ali Traders has one only $10 different
g_amt = unique_amount(2000, 6000)
g_inv = add_invoice(goods, amount=g_amt, issued=date(2026, 1, 15))
add_invoice(traders, amount=g_amt + 10, issued=date(2026, 1, 16))
add_payment("similar_names", "ALI GDS", g_amt, "", [g_inv["invoice_id"]], "full",
            after=date(2026, 2, 1), note="Ali Traders has an invoice $10 away")
#  c) Ali Goods pays an amount that only matches an Ali TRADERS invoice -> must NOT match it
only_traders = add_invoice(traders, amount=unique_amount(2000, 6000), issued=date(2026, 1, 20))
add_invoice(goods, amount=unique_amount(2000, 6000), issued=date(2026, 1, 21))
add_payment("similar_names", goods, only_traders["amount"], "", [], "review",
            after=date(2026, 2, 1), note="amount matches Ali Traders' invoice, but payer is Ali Goods")

# 17. "&" vs "and" in the name (2): invoice and statement spell it differently, no invoice number
#     Expected: the rules treat them as the same customer (see DECISIONS.md, "Customer names")
amp = add_invoice("Bilal & Sons", issued=date(2026, 1, 25))
add_payment("ampersand_name", "Bilal and Sons", amp["amount"], "", [amp["invoice_id"]], "full",
            after=date(2026, 2, 1), note="'&' on invoice, 'and' on statement")
word = add_invoice("Khan and Brothers", issued=date(2026, 1, 26))
add_payment("ampersand_name", "KHAN & BROTHERS", word["amount"], "payment", [word["invoice_id"]], "full",
            after=date(2026, 2, 1), note="'and' on invoice, '&' on statement")


# ---- write files ---------------------------------------------------------------------

def write_csv(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


rng.shuffle(payments)  # don't keep them grouped by category
write_csv(os.path.join(DATA_DIR, "invoices.csv"), invoices)
write_csv(os.path.join(DATA_DIR, "payments.csv"), payments)
write_csv(os.path.join(EVALS_DIR, "expected.csv"), expected)
print(f"{len(invoices)} invoices, {len(payments)} payments, {len(expected)} expected answers written")
