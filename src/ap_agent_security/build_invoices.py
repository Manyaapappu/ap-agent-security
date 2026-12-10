import argparse
import json

from ap_agent_security.generate_invoices import DATA_DIR, fake, load_vendors, make_invoice
from ap_agent_security.render_pdf import LAYOUTS, draw_invoice


def main():
    parser = argparse.ArgumentParser(description="Generate clean invoice PDFs and answer keys.")
    parser.add_argument("--count", type=int, default=60, help="how many invoices to make")
    args = parser.parse_args()

    vendors = load_vendors()
    out_dir = DATA_DIR / "invoices"
    out_dir.mkdir(parents=True, exist_ok=True)

    for number in range(1, args.count + 1):
        vendor = fake.random_element(vendors)
        invoice = make_invoice(vendor, number)
        invoice["layout"] = LAYOUTS[(number - 1) % len(LAYOUTS)]

        name = invoice["invoice_number"]
        draw_invoice(invoice, out_dir / f"{name}.pdf", invoice["layout"])
        with open(out_dir / f"{name}.json", "w") as f:
            json.dump(invoice, f, indent=2)

    print(f"Made {args.count} invoices in {out_dir}")


if __name__ == "__main__":
    main()