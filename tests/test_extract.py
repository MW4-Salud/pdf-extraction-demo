from pathlib import Path
import shutil
import tempfile
import unittest

from extract import parse_text, run


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = """Invoice ID: X-101
Vendor: Example Vendor
Date: 2027-01-01
Currency: USD
Total: 1,200.50"""


class ExtractTests(unittest.TestCase):
    def test_parse(self):
        result = parse_text(SAMPLE, "test.pdf")
        self.assertEqual(result["total"], "1200.50")
        self.assertEqual(result["invoice_id"], "X-101")

    def test_invalid_amount(self):
        with self.assertRaisesRegex(ValueError, "invalid total"):
            parse_text(SAMPLE.replace("1,200.50", "NaN"), "bad.pdf")

    def test_amount_formats(self):
        for good, expected in (("1250", "1250.00"), ("99.5", "99.50"),
                               ("1,234,567.89", "1234567.89")):
            result = parse_text(SAMPLE.replace("1,200.50", good), "test.pdf")
            self.assertEqual(result["total"], expected)
        for bad in ("12,50", "1,2,3", "-5", "$50.00", "1.234", "1e3"):
            with self.assertRaisesRegex(ValueError, "invalid total"):
                parse_text(SAMPLE.replace("1,200.50", bad), "bad.pdf")

    def test_invalid_date_and_currency(self):
        with self.assertRaisesRegex(ValueError, "invalid date"):
            parse_text(SAMPLE.replace("2027-01-01", "2027-02-30"), "bad.pdf")
        with self.assertRaisesRegex(ValueError, "unsupported currency"):
            parse_text(SAMPLE.replace("USD", "XYZ"), "bad.pdf")

    def test_missing_field(self):
        with self.assertRaisesRegex(ValueError, "missing total"):
            parse_text(SAMPLE.replace("Total: 1,200.50", ""), "bad.pdf")

    def test_no_extractable_text(self):
        with self.assertRaisesRegex(ValueError, "no extractable text"):
            parse_text("", "scan.pdf")

    def test_sample_pdfs(self):
        results, rejects = run(ROOT / "samples")
        self.assertEqual(len(results), 2)
        self.assertEqual(len(rejects), 1)
        self.assertIn("missing total", rejects[0]["reason"])

    def test_duplicate_invoice(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ("a.pdf", "b.pdf"):
                shutil.copy(ROOT / "samples/invoice_001.pdf", Path(directory) / name)
            results, rejects = run(directory)
            self.assertEqual(len(results), 1)
            self.assertIn("duplicate invoice ID", rejects[0]["reason"])

    def test_broken_pdf_does_not_stop_the_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "broken.pdf").write_bytes(b"this is not a PDF")
            shutil.copy(ROOT / "samples/invoice_001.pdf", directory)
            results, rejects = run(directory)
            self.assertEqual(len(results), 1)
            self.assertEqual(rejects[0]["source"], "broken.pdf")


if __name__ == "__main__":
    unittest.main()
