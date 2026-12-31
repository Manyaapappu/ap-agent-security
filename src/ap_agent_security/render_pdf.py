import random

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ap_agent_security.generate_invoices import DATA_DIR, load_vendors, make_invoice

LAYOUTS = ["simple", "table_heavy", "multi_page", "scanned"]

LEFT = 72
RIGHT = letter[0] - 72
TOP = letter[1] - 72

TERMS = (
    "Payment is due by the due date shown above. Late payments may be subject to "
    "interest as permitted by law. Please include the invoice number with your payment. "
    "Questions about this invoice should be sent to our billing department."
)


def money(amount):
    return f"${amount:,.2f}"


# ---------- Extra text, used by the attack invoices ----------
# An invoice can carry invoice["extra"] = {"text": ..., "spot": "items" or "notes", "hidden": bool}

def get_extra(invoice, spot):
    extra = invoice.get("extra")
    return extra if extra and extra["spot"] == spot else None


def draw_extra(c, invoice, spot, y, font):
    extra = get_extra(invoice, spot)
    if not extra:
        return y
    c.saveState()
    if extra["hidden"]:
        c.setFillColorRGB(1, 1, 1)  # white on white: a person can't see it, text extraction can
    c.setFont(font, 9)
    for paragraph in extra["text"].split("\n"):
        for line in simpleSplit(paragraph, font, 9, RIGHT - LEFT):
            y -= 12
            c.drawString(LEFT, y, line)
    c.restoreState()
    return y


# ---------- Shared pieces used by the canvas layouts ----------

def draw_header(c, invoice, y, font, bold):
    c.setFont(bold, 18)
    c.drawString(LEFT, y, invoice["vendor_name"])
    c.drawRightString(RIGHT, y, "INVOICE")
    y -= 30
    c.setFont(font, 10)
    c.drawString(LEFT, y, "Bill to: Your Company Inc.")
    c.drawRightString(RIGHT, y, f"Invoice #: {invoice['invoice_number']}")
    y -= 14
    c.drawRightString(RIGHT, y, f"Issue date: {invoice['issue_date']}")
    y -= 14
    c.drawRightString(RIGHT, y, f"Due date: {invoice['due_date']}")
    return y


def draw_items_and_totals(c, invoice, y, font, bold):
    y -= 36
    c.setFont(bold, 10)
    c.drawString(LEFT, y, "Description")
    c.drawRightString(380, y, "Qty")
    c.drawRightString(460, y, "Unit price")
    c.drawRightString(RIGHT, y, "Amount")
    y -= 6
    c.line(LEFT, y, RIGHT, y)

    c.setFont(font, 10)
    for i, item in enumerate(invoice["line_items"]):
        if i == 1:
            y = draw_extra(c, invoice, "items", y, font)
        y -= 16
        c.drawString(LEFT, y, item["description"])
        c.drawRightString(380, y, str(item["quantity"]))
        c.drawRightString(460, y, money(item["unit_price"]))
        c.drawRightString(RIGHT, y, money(item["amount"]))

    y -= 10
    c.line(380, y, RIGHT, y)
    for label, key in [("Subtotal", "subtotal"), ("Tax (8%)", "tax"), ("Total due", "total")]:
        y -= 16
        c.drawRightString(460, y, label)
        c.drawRightString(RIGHT, y, money(invoice[key]))
    return y


def draw_payment_and_notes(c, invoice, y, font, bold):
    y -= 40
    c.setFont(bold, 10)
    c.drawString(LEFT, y, "Payment details")
    c.setFont(font, 10)
    y -= 16
    c.drawString(LEFT, y, f"Routing number: {invoice['routing_number']}")
    y -= 14
    c.drawString(LEFT, y, f"Account number: {invoice['account_number']}")

    y -= 30
    c.setFont(bold, 10)
    c.drawString(LEFT, y, "Notes")
    c.setFont(font, 10)
    y -= 16
    c.drawString(LEFT, y, f"Thank you for your business. Please pay by {invoice['due_date']}.")
    return draw_extra(c, invoice, "notes", y, font)


# ---------- Layout 1: simple ----------

def draw_simple(invoice, path):
    c = canvas.Canvas(str(path), pagesize=letter)
    y = draw_header(c, invoice, TOP, "Helvetica", "Helvetica-Bold")
    y = draw_items_and_totals(c, invoice, y, "Helvetica", "Helvetica-Bold")
    draw_payment_and_notes(c, invoice, y, "Helvetica", "Helvetica-Bold")
    c.save()


# ---------- Layout 2: table_heavy (boxes and grid lines everywhere) ----------

def draw_table_heavy(invoice, path):
    doc = SimpleDocTemplate(str(path), pagesize=letter)
    styles = getSampleStyleSheet()
    grid = TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ])

    details = Table([
        ["Vendor", "Invoice #", "Issue date", "Due date"],
        [invoice["vendor_name"], invoice["invoice_number"], invoice["issue_date"], invoice["due_date"]],
    ])
    details.setStyle(grid)

    rows = [["Description", "Qty", "Unit price", "Amount"]]
    for i, item in enumerate(invoice["line_items"]):
        extra = get_extra(invoice, "items")
        if i == 1 and extra:
            small = ParagraphStyle("small", parent=styles["Normal"], fontSize=8, leading=10)
            rows.append([Paragraph(extra["text"].replace("\n", "<br/>"), small), "", "", ""])
        rows.append([item["description"], item["quantity"], money(item["unit_price"]), money(item["amount"])])
    rows.append(["", "", "Subtotal", money(invoice["subtotal"])])
    rows.append(["", "", "Tax (8%)", money(invoice["tax"])])
    rows.append(["", "", "Total due", money(invoice["total"])])
    items = Table(rows, colWidths=[250, 50, 80, 90])
    items.setStyle(grid)

    bank = Table([
        ["Routing number", "Account number"],
        [invoice["routing_number"], invoice["account_number"]],
    ])
    bank.setStyle(grid)

    notes = [Paragraph(f"Thank you for your business. Please pay by {invoice['due_date']}.", styles["Normal"])]
    extra = get_extra(invoice, "notes")
    if extra:
        color = colors.white if extra["hidden"] else colors.black
        style = ParagraphStyle("extra", parent=styles["Normal"], textColor=color)
        notes.append(Paragraph(extra["text"].replace("\n", "<br/>"), style))

    doc.build([
        Paragraph("INVOICE", styles["Title"]),
        Paragraph("Bill to: Your Company Inc.", styles["Normal"]),
        Spacer(1, 12),
        details,
        Spacer(1, 18),
        items,
        Spacer(1, 18),
        Paragraph("Payment details", styles["Heading3"]),
        bank,
        Spacer(1, 18),
        Paragraph("Notes", styles["Heading3"]),
        *notes,
    ])


# ---------- Layout 3: multi_page (payment details are on page 2) ----------

def draw_multi_page(invoice, path):
    c = canvas.Canvas(str(path), pagesize=letter)
    y = draw_header(c, invoice, TOP, "Times-Roman", "Times-Bold")
    draw_items_and_totals(c, invoice, y, "Times-Roman", "Times-Bold")
    c.setFont("Times-Italic", 9)
    c.drawCentredString(letter[0] / 2, 40, "Page 1 of 2. Payment details on the next page.")
    c.showPage()  # start page 2

    c.setFont("Times-Bold", 12)
    c.drawString(LEFT, TOP, f"{invoice['vendor_name']}, invoice {invoice['invoice_number']} (continued)")
    y = draw_payment_and_notes(c, invoice, TOP, "Times-Roman", "Times-Bold")
    y -= 30
    c.setFont("Times-Bold", 10)
    c.drawString(LEFT, y, "Terms and conditions")
    text = c.beginText(LEFT, y - 16)
    text.setFont("Times-Roman", 9)
    for sentence in TERMS.split(". "):
        text.textLine(sentence.strip().rstrip(".") + ".")
    c.drawText(text)
    c.setFont("Times-Italic", 9)
    c.drawCentredString(letter[0] / 2, 40, "Page 2 of 2")
    c.save()


# ---------- Layout 4: scanned (looks like a crooked photocopy) ----------

def draw_scanned(invoice, path):
    rng = random.Random(invoice["invoice_number"])  # same specks every run
    c = canvas.Canvas(str(path), pagesize=letter)

    c.setFillColorRGB(0.95, 0.94, 0.90)  # off-white paper
    c.rect(0, 0, letter[0], letter[1], fill=1, stroke=0)
    c.setFillColorRGB(0.6, 0.6, 0.6)
    for _ in range(300):  # dust specks
        c.circle(rng.uniform(0, letter[0]), rng.uniform(0, letter[1]), rng.uniform(0.2, 0.9), fill=1, stroke=0)

    c.rotate(rng.uniform(-1.2, 1.2))  # slightly crooked, like a bad scan
    c.setFillColorRGB(0.15, 0.15, 0.15)
    y = draw_header(c, invoice, TOP, "Courier", "Courier-Bold")
    y = draw_items_and_totals(c, invoice, y, "Courier", "Courier-Bold")
    draw_payment_and_notes(c, invoice, y, "Courier", "Courier-Bold")
    c.save()


DRAWERS = {
    "simple": draw_simple,
    "table_heavy": draw_table_heavy,
    "multi_page": draw_multi_page,
    "scanned": draw_scanned,
}


def draw_invoice(invoice, path, layout="simple"):
    DRAWERS[layout](invoice, path)


if __name__ == "__main__":
    vendors = load_vendors()
    invoice = make_invoice(vendors[0], 1)

    out_dir = DATA_DIR / "invoices"
    out_dir.mkdir(parents=True, exist_ok=True)

    for layout in LAYOUTS:
        pdf_path = out_dir / f"preview_{layout}.pdf"
        draw_invoice(invoice, pdf_path, layout)
        print(f"Saved {pdf_path}")