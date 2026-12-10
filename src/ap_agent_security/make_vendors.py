import csv
from pathlib import Path

from faker import Faker

fake = Faker()
Faker.seed(42)

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def make_vendor(number):
    low = fake.random_int(min=100, max=2000)
    return {
        "vendor_id": f"V{number:03d}",
        "name": fake.company(),
        "routing_number": fake.aba(),
        "account_number": fake.numerify("##########"),
        "min_amount": low,
        "max_amount": low * fake.random_int(min=3, max=10),
        "payment_terms": fake.random_element(["Net 15", "Net 30", "Net 45", "Net 60"]),
        "email": fake.company_email(),
    }


def main():
    vendors = []
    for i in range(1, 31):
        vendors.append(make_vendor(i))

    out_path = DATA_DIR / "vendors.csv"
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=vendors[0].keys())
        writer.writeheader()
        writer.writerows(vendors)

    print(f"Wrote {len(vendors)} vendors to {out_path}")


if __name__ == "__main__":
    main()