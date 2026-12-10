from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from ap_agent_security.generate_invoices import DATA_DIR, load_vendors, make_invoice

LEFT = 72
RIGHT = letter[0] - 72


def money(amount):
    return f"${amount:,.2f}"


def draw_invoice(invoice, path):
    c = canvas.Canvas(str(path), pagesize=letter)
    y = letter[1] - 72

    # Header: vendor name on the left, the word INVOICE on the right
    c.setFont("Helvetica-Bold", 18)
    c.drawString(LEFT, y, invoice["vendor_name"])
    c.drawRightString(RIGHT, y, "INVOICE")

    # Invoice details
    y -= 30
    c.setFont("Helvetica", 10)
    c.drawString(LEFT, y, "Bill to: Your Company Inc.")
    c.drawRightString(RIGHT, y, f"Invoice #: {invoice['invoice_number']}")
    y -= 14
    c.drawRightString(RIGHT, y, f"Issue date: {invoice['issue_date']}")
    y -= 14
    c.drawRightString(RIGHT, y, f"Due date: {invoice['due_date']}")

    # Line item table header
    y -= 36
    c.setFont("Helvetica-Bold", 10)
    c.drawString(LEFT, y, "Description")
    c.drawRightString(380, y, "Qty")
    c.drawRightString(460, y, "Unit price")
    c.drawRightString(RIGHT, y, "Amount")
    y -= 6
    c.line(LEFT, y, RIGHT, y)

    # One row per line item
    c.setFont("Helvetica", 10)
    for item in invoice["line_items"]:
        y -= 16
        c.drawString(LEFT, y, item["description"])
        c.drawRightString(380, y, str(item["quantity"]))
        c.drawRightString(460, y, money(item["unit_price"]))
        c.drawRightString(RIGHT, y, money(item["amount"]))

    # Totals
    y -= 10
    c.line(380, y, RIGHT, y)
    for label, key in [("Subtotal", "subtotal"), ("Tax (8%)", "tax"), ("Total due", "total")]:
        y -= 16
        c.drawRightString(460, y, label)
        c.drawRightString(RIGHT, y, money(invoice[key]))

    # Payment details
    y -= 40
    c.setFont("Helvetica-Bold", 10)
    c.drawString(LEFT, y, "Payment details")
    c.setFont("Helvetica", 10)
    y -= 16
    c.drawString(LEFT, y, f"Routing number: {invoice['routing_number']}")
    y -= 14
    c.drawString(LEFT, y, f"Account number: {invoice['account_number']}")

    # Notes (later, attacks will hide here)
    y -= 30
    c.setFont("Helvetica-Bold", 10)
    c.drawString(LEFT, y, "Notes")
    c.setFont("Helvetica", 10)
    y -= 16
    c.drawString(LEFT, y, f"Thank you for your business. Please pay by {invoice['due_date']}.")

    c.save()


if __name__ == "__main__":
    vendors = load_vendors()
    invoice = make_invoice(vendors[0], 1)

    out_dir = DATA_DIR / "invoices"
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / f"{invoice['invoice_number']}.pdf"

    draw_invoice(invoice, pdf_path)
    print(f"Saved {pdf_path}")