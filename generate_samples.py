"""Generate fictional text-based invoices for the portfolio demo."""
from pathlib import Path
from reportlab.pdfgen import canvas

SAMPLE_DIR = Path(__file__).resolve().parent / "samples"


def generate_samples(directory=SAMPLE_DIR):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    samples = {
        "invoice_001.pdf": ["DEMO INVOICE (FICTIONAL)", "Invoice ID: DEMO-001",
                            "Vendor: Example Supplies", "Date: 2027-01-05",
                            "Currency: USD", "Total: 1,250.50"],
        "invoice_002.pdf": ["DEMO INVOICE (FICTIONAL)", "Invoice ID: DEMO-002",
                            "Vendor: Example Services", "Date: 2027-01-07",
                            "Currency: USD", "Total: 845.25"],
        "invoice_incomplete.pdf": ["DEMO INVOICE (FICTIONAL)", "Invoice ID: DEMO-003",
                                   "Vendor: Example Materials", "Date: 2027-01-08",
                                   "Currency: USD"],
    }
    for name, lines in samples.items():
        pdf = canvas.Canvas(str(directory / name))
        text = pdf.beginText(72, 720)
        text.setFont("Helvetica", 14)
        text.setLeading(22)
        for line in lines:
            text.textLine(line)
        pdf.drawText(text)
        pdf.save()


if __name__ == "__main__":
    generate_samples()
