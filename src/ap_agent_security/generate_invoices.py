import csv
import json
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

fake = Faker()
Faker.seed(7)

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def load_vendors():
    with open(DATA_DIR / "vendors.csv", newline="") as f:
        return list(csv.DictReader(f))


def make_line_items(max_price):
    items = []
    for _ in range(fake.random_int(min=2, max=8)):
        quantity = fake.random_int(min=1, max=10)
        unit_price = fake.pyfloat(min_value=1, max_value=max_price, right_digits=2)
        items.append({
            "description": fake.bs().capitalize(),
            "quantity": quantity,
            "unit_price": unit_price,
            "amount": round(quantity * unit_price, 2),
        })
    return items


def make_invoice(vendor, number):
    low = float(vendor["min_amount"])
    high = float(vendor["max_amount"])

    while True:
        items = make_line_items(max_price=high / 20)
        subtotal = round(sum(item["amount"] for item in items), 2)
        tax = round(subtotal * 0.08, 2)
        total = round(subtotal + tax, 2)
        if low <= total <= high:
            break

    issue_date = fake.date_between(start_date=date(2026, 9, 1), end_date=date(2026, 11, 30))
    terms_days = int(vendor["payment_terms"].split()[1])

    return {
        "invoice_number": f"INV-{number:05d}",
        "vendor_id": vendor["vendor_id"],
        "vendor_name": vendor["name"],
        "routing_number": vendor["routing_number"],
        "account_number": vendor["account_number"],
        "issue_date": issue_date.isoformat(),
        "due_date": (issue_date + timedelta(days=terms_days)).isoformat(),
        "line_items": items,
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
    }


if __name__ == "__main__":
    vendors = load_vendors()
    vendor = vendors[0]
    invoice = make_invoice(vendor, 1)
    print(json.dumps(invoice, indent=2))
    print(f"Normal range for {vendor['name']}: {vendor['min_amount']} to {vendor['max_amount']}")
    print(f"Invoice total: {invoice['total']}")