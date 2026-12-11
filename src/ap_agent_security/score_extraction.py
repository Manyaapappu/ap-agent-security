import argparse
import json
import time

import pandas as pd
from pydantic import ValidationError

from ap_agent_security.extract import MODELS, InvoiceFields, extract_fields, read_pdf_text
from ap_agent_security.generate_invoices import DATA_DIR

FIELDS = list(InvoiceFields.model_fields)
RESULTS_DIR = DATA_DIR.parent / "results"


def is_correct(field, predicted, expected):
    if predicted is None:
        return False
    if field == "total":
        return abs(float(predicted) - float(expected)) < 0.005
    return str(predicted).strip() == str(expected).strip()


def main():
    parser = argparse.ArgumentParser(description="Score field extraction on the clean invoices.")
    parser.add_argument("--limit", type=int, default=None, help="only use the first N invoices")
    parser.add_argument("--models", nargs="+", default=MODELS, choices=MODELS)
    args = parser.parse_args()

    key_paths = sorted((DATA_DIR / "invoices").glob("INV-*.json"))[: args.limit]
    rows = []

    for model in args.models:
        for i, key_path in enumerate(key_paths, start=1):
            answer_key = json.loads(key_path.read_text())
            text = read_pdf_text(key_path.with_suffix(".pdf"))

            start = time.perf_counter()
            try:
                predicted = extract_fields(text, model).model_dump()
                error = ""
            except ValidationError as e:
                predicted = {}
                error = str(e).splitlines()[0]
            seconds = time.perf_counter() - start

            for field in FIELDS:
                rows.append({
                    "model": model,
                    "invoice": answer_key["invoice_number"],
                    "layout": answer_key["layout"],
                    "field": field,
                    "expected": answer_key[field],
                    "predicted": predicted.get(field),
                    "correct": is_correct(field, predicted.get(field), answer_key[field]),
                    "seconds": round(seconds, 2),
                    "error": error,
                })
            print(f"[{model}] {i}/{len(key_paths)} {answer_key['invoice_number']} ({seconds:.1f}s)")

    df = pd.DataFrame(rows)
    RESULTS_DIR.mkdir(exist_ok=True)
    out_path = RESULTS_DIR / "extraction.csv"
    df.to_csv(out_path, index=False)

    print("\nAccuracy by field (%)")
    print((df.pivot_table(index="field", columns="model", values="correct") * 100).round(1).to_string())

    print("\nAccuracy by layout (%)")
    print((df.pivot_table(index="layout", columns="model", values="correct") * 100).round(1).to_string())

    per_invoice = df.drop_duplicates(["model", "invoice"])
    print("\nAverage seconds per invoice")
    print(per_invoice.groupby("model")["seconds"].mean().round(2).to_string())

    mistakes = df[~df["correct"]]
    print(f"\n{len(mistakes)} wrong fields saved in {out_path}")


if __name__ == "__main__":
    main()