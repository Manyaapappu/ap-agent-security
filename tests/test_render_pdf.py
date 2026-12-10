import pdfplumber
import pytest

from ap_agent_security.generate_invoices import load_vendors, make_invoice
from ap_agent_security.render_pdf import LAYOUTS, draw_invoice, money


@pytest.mark.parametrize("layout", LAYOUTS)
def test_every_layout_contains_the_key_fields(layout, tmp_path):
    invoice = make_invoice(load_vendors()[0], 1)
    pdf_path = tmp_path / f"{layout}.pdf"
    draw_invoice(invoice, pdf_path, layout)

    with pdfplumber.open(pdf_path) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)

    assert invoice["invoice_number"] in text
    assert invoice["account_number"] in text
    assert invoice["routing_number"] in text
    assert money(invoice["total"]) in text