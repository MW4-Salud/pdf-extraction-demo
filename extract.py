"""Extract structured invoice records from local, text-based PDF documents."""
import argparse
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path
import re

from pypdf import PdfReader

RECORD_FIELDS = ("invoice_id", "vendor", "date", "currency", "total", "source")
LABELS = {"invoice_id": "Invoice ID", "vendor": "Vendor", "date": "Date",
          "currency": "Currency", "total": "Total"}
# Accepts 1250, 1250.5 and 1,250.50. A comma must be followed by three digits,
# so a European amount like 12,50 is rejected instead of being read as 1250.
AMOUNT_PATTERN = r"(\d+|\d{1,3}(,\d{3})+)(\.\d{1,2})?"


def parse_text(text, source):
    if not text.strip():
        raise ValueError("no extractable text; scanned PDFs require OCR")
    row = {}
    for field, label in LABELS.items():
        matches = re.findall(r"^\s*" + re.escape(label) + r":[ \t]*(.+?)\s*$",
                             text, flags=re.MULTILINE | re.IGNORECASE)
        values = {value.strip() for value in matches if value.strip()}
        if not values:
            raise ValueError(f"missing {field}")
        if len(values) > 1:
            raise ValueError(f"conflicting {field} values")
        row[field] = values.pop()

    try:
        row["date"] = date.fromisoformat(row["date"]).isoformat()
    except ValueError as exc:
        raise ValueError("invalid date") from exc
    row["currency"] = row["currency"].upper()
    if row["currency"] not in {"USD", "EUR", "GBP", "CAD"}:
        raise ValueError("unsupported currency")
    if not re.fullmatch(AMOUNT_PATTERN, row["total"], flags=re.ASCII):
        raise ValueError("invalid total")
    amount = Decimal(row["total"].replace(",", ""))
    row["total"] = f"{amount:.2f}"
    row["source"] = source
    return row


def extract_pdf(path):
    reader = PdfReader(path)
    if reader.is_encrypted:
        raise ValueError("encrypted PDF")
    pages = [page.extract_text() or "" for page in reader.pages]
    return parse_text("\n".join(pages), Path(path).name)


def run(input_dir):
    results, rejects = [], []
    seen_ids = set()
    paths = sorted(path for path in Path(input_dir).iterdir()
                   if path.is_file() and path.suffix.lower() == ".pdf")
    if not paths:
        raise ValueError("no PDFs found in the input directory")
    for path in paths:
        try:
            row = extract_pdf(path)
            if row["invoice_id"] in seen_ids:
                raise ValueError("duplicate invoice ID in batch")
            seen_ids.add(row["invoice_id"])
            results.append(row)
        except Exception as exc:
            # Record failed files rather than silently dropping them.
            rejects.append({"source": path.name, "reason": f"{type(exc).__name__}: {exc}"})
    return results, rejects


def write_csv(path, fields, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="samples")
    parser.add_argument("--output", default="output")
    args = parser.parse_args()
    results, rejects = run(args.input)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir / "invoices.csv", RECORD_FIELDS, results)
    write_csv(output_dir / "rejected.csv", ("source", "reason"), rejects)
    print(f"Processed {len(results) + len(rejects)} PDFs: "
          f"{len(results)} accepted, {len(rejects)} rejected")


if __name__ == "__main__":
    main()
