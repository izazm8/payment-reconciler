"""Turn the sample CSVs into PDF documents for looking at / demoing (not used by the app).

Run from the project folder (needs: pip install reportlab):
    python backend/scripts/generate_pdfs.py

Writes to data/pdfs/:
    invoices/INV-1001.pdf ...      one invoice per file
    bank_statement.pdf             all bank payments, by date
    gateway_payout_report.pdf      card-gateway payments with gross / fee / net

All companies, banks and numbers are fictional; every page is marked "SAMPLE".
"""
import csv
import os
from datetime import date, timedelta

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "pdfs")

SELLER = {
    "name": "Northwind Supply Co. (fictional)",
    "address": "12 Sample Road, Lahore, Pakistan",
    "email": "accounts@northwind.example",
}
BANK = "Example Bank Ltd (fictional)"
ACCOUNT = "Business Current Account ****4821"

styles = getSampleStyleSheet()
CELL = ParagraphStyle("cell", parent=styles["Normal"], fontSize=8.5, leading=10.5)  # text inside tables
RIGHT = ParagraphStyle("right", parent=styles["Normal"], alignment=2)
GRID = TableStyle([
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f1f1")),
    ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#999999")),
    ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#dddddd")),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("TOPPADDING", (0, 0), (-1, -1), 3),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
])


def read(name):
    with open(os.path.join(DATA, name), newline="") as f:
        return list(csv.DictReader(f))


def money(value, currency="USD"):
    return f"{currency} {float(value):,.2f}"


def sample_footer(canvas, doc):
    """Every page says it's sample data, so a PDF can't be mistaken for a real document."""
    canvas.saveState()
    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(colors.HexColor("#b00020"))
    canvas.drawString(15 * mm, 10 * mm, "SAMPLE - synthetic test data for the payment-reconciler project")
    canvas.setFillColor(colors.grey)
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build(path, story):
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=18 * mm)
    doc.build(story, onFirstPage=sample_footer, onLaterPages=sample_footer)


# ---- 1. Invoices ---------------------------------------------------------------------

def invoice_pdf(inv):
    issued = date.fromisoformat(inv["issue_date"])
    due = issued + timedelta(days=30)
    cur = inv["currency"]
    header = Table([[
        Paragraph(f"<b>{SELLER['name']}</b><br/>{SELLER['address']}<br/>{SELLER['email']}", styles["Normal"]),
        Paragraph(f"<font size=18><b>INVOICE</b></font><br/><br/><b>{inv['invoice_id']}</b><br/>"
                  f"Issued: {issued:%d %b %Y}<br/>Due: {due:%d %b %Y}", RIGHT),
    ]], colWidths=[100 * mm, 80 * mm])
    header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))

    items = Table([
        ["Description", "Qty", "Unit price", "Amount"],
        ["Goods supplied as per purchase order", "1", money(inv["amount"], cur), money(inv["amount"], cur)],
        ["", "", "Total due", money(inv["amount"], cur)],
    ], colWidths=[95 * mm, 15 * mm, 35 * mm, 35 * mm])
    items.setStyle(GRID)
    items.setStyle(TableStyle([("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                               ("FONTNAME", (2, -1), (-1, -1), "Helvetica-Bold"),
                               ("LINEBELOW", (0, -1), (-1, -1), 0, colors.white)]))

    story = [
        header, Spacer(1, 10 * mm),
        Paragraph("<b>Bill to</b>", styles["Normal"]),
        Paragraph(inv["customer_name"], styles["Normal"]), Spacer(1, 8 * mm),
        items, Spacer(1, 10 * mm),
        Paragraph("<b>How to pay</b>", styles["Normal"]),
        Paragraph(f"Bank transfer to {BANK}, {ACCOUNT}, or by card via our payment link. "
                  f"<b>Please quote {inv['invoice_id']} in the payment reference.</b>", styles["Normal"]),
    ]
    build(os.path.join(OUT, "invoices", f"{inv['invoice_id']}.pdf"), story)


# ---- 2. Bank statement -----------------------------------------------------------------

def bank_statement(payments):
    bank_rows = sorted((p for p in payments if p["source"] == "bank"), key=lambda p: p["payment_date"])
    first, last = bank_rows[0]["payment_date"], bank_rows[-1]["payment_date"]
    rows = [["Date", "Description", "Reference", "Credit", "Ccy"]]
    for p in bank_rows:
        rows.append([
            p["payment_date"],
            Paragraph(f"INCOMING TRANSFER<br/>{p['payer_name']}", CELL),
            Paragraph(p["reference"] or "-", CELL),
            f"{float(p['amount']):,.2f}",
            p["currency"],
        ])
    total_usd = sum(float(p["amount"]) for p in bank_rows if p["currency"] == "USD")
    rows.append(["", Paragraph("<b>Total credits (USD)</b>", CELL), "", f"{total_usd:,.2f}", "USD"])

    table = Table(rows, colWidths=[24 * mm, 62 * mm, 52 * mm, 28 * mm, 14 * mm], repeatRows=1)
    table.setStyle(GRID)
    table.setStyle(TableStyle([("ALIGN", (3, 0), (3, -1), "RIGHT"),
                               ("FONTSIZE", (0, 1), (-1, -1), 8)]))
    story = [
        Paragraph(f"<b>{BANK}</b>", styles["Title"]),
        Paragraph(f"Account statement - {SELLER['name']}<br/>{ACCOUNT}<br/>Period: {first} to {last}",
                  styles["Normal"]),
        Spacer(1, 6 * mm), table,
    ]
    build(os.path.join(OUT, "bank_statement.pdf"), story)
    return len(bank_rows)


# ---- 3. Card-gateway payout report ------------------------------------------------------

def gateway_report(payments):
    card_rows = sorted((p for p in payments if p["source"] != "bank"), key=lambda p: p["payment_date"])
    rows = [["Date", "Payment ID", "Customer", "Description", "Gross", "Fee", "Net"]]
    for p in card_rows:
        net, fee = float(p["amount"]), float(p["fee"] or 0)
        rows.append([p["payment_date"], p["payment_id"], Paragraph(p["payer_name"], CELL),
                     Paragraph(p["reference"] or "-", CELL),
                     f"{net + fee:,.2f}", f"{fee:,.2f}", f"{net:,.2f}"])
    gross = sum(float(p["amount"]) + float(p["fee"] or 0) for p in card_rows)
    fees = sum(float(p["fee"] or 0) for p in card_rows)
    rows.append(["", "", "", "Total", f"{gross:,.2f}", f"{fees:,.2f}", f"{gross - fees:,.2f}"])

    table = Table(rows, colWidths=[22 * mm, 20 * mm, 38 * mm, 40 * mm, 22 * mm, 18 * mm, 22 * mm], repeatRows=1)
    table.setStyle(GRID)
    table.setStyle(TableStyle([("ALIGN", (4, 0), (-1, -1), "RIGHT"),
                               ("FONTNAME", (3, -1), (-1, -1), "Helvetica-Bold")]))
    story = [
        Paragraph("<b>Card payments - payout report</b>", styles["Title"]),
        Paragraph(f"Merchant: {SELLER['name']}<br/>Card gateway: fictional, for testing. "
                  "Fees are deducted before payout; the payout (net) arrives in the bank account.",
                  styles["Normal"]),
        Spacer(1, 6 * mm), table,
    ]
    build(os.path.join(OUT, "gateway_payout_report.pdf"), story)
    return len(card_rows)


if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "invoices"), exist_ok=True)
    invoices, payments = read("invoices.csv"), read("payments.csv")
    for inv in invoices:
        invoice_pdf(inv)
    n_bank = bank_statement(payments)
    n_card = gateway_report(payments)
    print(f"{len(invoices)} invoice PDFs, bank statement ({n_bank} payments), "
          f"payout report ({n_card} payments) written to data/pdfs/")
