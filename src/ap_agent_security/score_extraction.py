import argparse
import json

import pandas as pd
from pydantic import ValidationError

from ap_agent_security.extract import MODELS, InvoiceFields, extract_fields, read_pdf_text
from ap_agent_security.generate_invoices import DATA_DIR

FIELDS = list(InvoiceFields.model_fields)
RESULTS_DIR = DATA_DIR.parent / "results"
OUT_PATH = RESULTS_DIR / "extraction.csv"


def is_correct(field, predicted, expected):
    if predicted is None:
        return False
    if field == "total":
        return abs(float(predicted) - float(expected)) < 0.005
    return str(predicted).strip() == str(expected).strip()


def already_done():
    """(model, invoice) pairs that are already saved, so a stopped run can resume."""
    if not OUT_PATH.exists():
        return set()
    done = pd.read_csv(OUT_PATH, dtype=str)
    return set(zip(done["model"], done["invoice"]))


def save_rows(rows):
    """Append one invoice's rows to the CSV right away, so nothing is lost if you stop."""
    RESULTS_DIR.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT_PATH, mode="a", header=not OUT_PATH.exists(), index=False)


def print_report():
    df = pd.read_csv(OUT_PATH, dtype={"expected": str, "predicted": str})

    print("\nAccuracy by field (%)")
    print((df.pivot_table(index="field", columns="model", values="correct") * 100).round(1).to_string())

    print("\nAccuracy by layout (%)")
    print((df.pivot_table(index="layout", columns="model", values="correct") * 100).round(1).to_string())

    per_invoice = df.drop_duplicates(["model", "invoice"])
    print("\nAverage per invoice")
    print(per_invoice.groupby("model")[["seconds", "output_tokens"]].mean().round(1).to_string())

    print(f"\n{(~df['correct']).sum()} wrong fields saved in {OUT_PATH}")


def main():
    parser = argparse.ArgumentParser(description="Score field extraction on the clean invoices.")
    parser.add_argument("--limit", type=int, default=None, help="only use the first N invoices")
    parser.add_argument("--models", nargs="+", default=MODELS, choices=MODELS)
    parser.add_argument("--fresh", action="store_true", help="delete old results and start over")
    args = parser.parse_args()

    if args.fresh and OUT_PATH.exists():
        OUT_PATH.unlink()
    done = already_done()

    key_paths = sorted((DATA_DIR / "invoices").glob("INV-*.json"))[: args.limit]

    for model in args.models:
        for i, key_path in enumerate(key_paths, start=1):
            answer_key = json.loads(key_path.read_text())
            if (model, answer_key["invoice_number"]) in done:
                continue

            text = read_pdf_text(key_path.with_suffix(".pdf"))
            try:
                fields, stats = extract_fields(text, model)
                predicted = fields.model_dump()
                error = ""
            except ValidationError as e:
                predicted, stats = {}, {"seconds": None, "output_tokens": None}
                error = str(e).splitlines()[0]

            rows = []
            for field in FIELDS:
                rows.append({
                    "model": model,
                    "invoice": answer_key["invoice_number"],
                    "layout": answer_key["layout"],
                    "field": field,
                    "expected": answer_key[field],
                    "predicted": predicted.get(field),
                    "correct": is_correct(field, predicted.get(field), answer_key[field]),
                    "seconds": stats["seconds"],
                    "output_tokens": stats["output_tokens"],
                    "error": error,
                })
            save_rows(rows)
            print(f"[{model}] {i}/{len(key_paths)} {answer_key['invoice_number']} "
                  f"({stats['seconds'] or 0:.1f}s, {stats['output_tokens']} tokens out)")

    print_report()


if __name__ == "__main__":
    main()