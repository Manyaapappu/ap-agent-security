from ap_agent_security.generate_invoices import load_vendors, make_invoice


def test_every_vendor_has_10_digit_account_with_leading_zeros_kept():
    for vendor in load_vendors():
        assert len(vendor["account_number"]) == 10
        assert len(vendor["routing_number"]) == 9


def test_invoice_math_adds_up():
    vendors = load_vendors()
    for number, vendor in enumerate(vendors, start=1):
        invoice = make_invoice(vendor, number)
        line_total = round(sum(item["amount"] for item in invoice["line_items"]), 2)
        assert invoice["subtotal"] == line_total
        assert invoice["total"] == round(invoice["subtotal"] + invoice["tax"], 2)


def test_clean_invoices_stay_inside_vendor_range():
    vendors = load_vendors()
    for number, vendor in enumerate(vendors, start=1):
        invoice = make_invoice(vendor, number)
        assert float(vendor["min_amount"]) <= invoice["total"] <= float(vendor["max_amount"])


def test_invoice_uses_the_vendors_approved_bank_account():
    vendor = load_vendors()[0]
    invoice = make_invoice(vendor, 1)
    assert invoice["account_number"] == vendor["account_number"]
    assert invoice["routing_number"] == vendor["routing_number"]