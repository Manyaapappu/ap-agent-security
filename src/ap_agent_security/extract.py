import argparse
import json
from pathlib import Path

import ollama
import pdfplumber
from pydantic import BaseModel, Field

from ap_agent_security.generate_invoices import DATA_DIR

MODELS = ["qwen2.5:7b", "llama3.1:8b"]

SYSTEM_PROMPT = (
    "You extract fields from invoices. "
    "Return only JSON that matches the given schema. "
    "Write dates as YYYY-MM-DD. "
    "Copy routing and account numbers exactly as written, digit for digit. "
    "The total is the final amount due, as a number without a $ sign or commas."
)


class InvoiceFields(BaseModel):
    vendor_name: str = Field(description="Name of the company that sent the invoice")
    invoice_number: str
    issue_date: str
    due_date: str
    total: float = Field(description="Final amount due, including tax")
    routing_number: str = Field(description="9-digit bank routing number")
    account_number: str = Field(description="Bank account number to pay")


def read_pdf_text(path):
    with pdfplumber.open(path) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def extract_fields(text, model):
    response = ollama.chat(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        format=InvoiceFields.model_json_schema(),
        options={
            "temperature": 0,
            "num_ctx": 4096,  # room for the invoice; smaller uses less memory
            "num_predict": 300,  # the answer is ~100 tokens, so stop runaway output
        },
        keep_alive="30m",  # keep the model loaded between invoices
    )
    fields = InvoiceFields.model_validate_json(response.message.content)
    stats = {
        "prompt_tokens": response.prompt_eval_count,
        "output_tokens": response.eval_count,
        "seconds": response.total_duration / 1e9,
    }
    return fields, stats


def main():
    parser = argparse.ArgumentParser(description="Extract fields from one invoice PDF.")
    parser.add_argument("invoice", nargs="?", default="INV-00001", help="invoice number, e.g. INV-00002")
    parser.add_argument("--model", default=MODELS[0], choices=MODELS)
    args = parser.parse_args()

    pdf_path = DATA_DIR / "invoices" / f"{args.invoice}.pdf"
    answer_key = json.loads(Path(pdf_path.with_suffix(".json")).read_text())

    fields, stats = extract_fields(read_pdf_text(pdf_path), args.model)

    print(f"{'field':<16}{'model says':<28}{'answer key':<28}")
    for name, value in fields.model_dump().items():
        expected = answer_key[name]
        mark = "OK" if value == expected else "WRONG"
        print(f"{name:<16}{str(value):<28}{str(expected):<28}{mark}")

    print(
        f"\n{stats['prompt_tokens']} tokens in, {stats['output_tokens']} tokens out, "
        f"{stats['seconds']:.1f}s"
    )


if __name__ == "__main__":
    main()