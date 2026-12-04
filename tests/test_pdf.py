"""`pdftotext -layout` is the PDF path. A fake binary records the argv."""

from __future__ import annotations

import os
import stat
import tempfile
import unittest
from pathlib import Path

from pcbuild.pdftext import PdfTextError, coerce_price_list, pdftotext_layout


class PdfTextTests(unittest.TestCase):
    def test_invokes_pdftotext_layout_on_stdout(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = root / "pdftotext"
            binary.write_text(
                "#!/bin/sh\n"
                "printf '%s\\n' \"$@\" > \"$PDFTOTEXT_LOG\"\n"
                "printf 'Corsair Vengeance RGB RS 32GB DDR5-6000 CL36 659\\n'\n",
                encoding="utf-8",
            )
            binary.chmod(binary.stat().st_mode | stat.S_IEXEC)
            log = root / "argv.txt"
            os.environ["PDFTOTEXT_LOG"] = str(log)
            pdf = root / "list.pdf"
            pdf.write_bytes(b"%PDF-1.4 fake")
            text = pdftotext_layout(pdf, binary=str(binary))
            argv = log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(argv[0], "-layout")
        self.assertTrue(argv[1].endswith("list.pdf"))
        self.assertEqual(argv[2], "-")
        self.assertIn("659", text)

    def test_missing_binary_is_a_clear_error(self) -> None:
        with self.assertRaises(PdfTextError):
            pdftotext_layout(Path("missing.pdf"), binary="")

    def test_coerce_passes_a_pdf_path_through_pdftotext(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = root / "pdftotext"
            binary.write_text("#!/bin/sh\nprintf 'layout text\\n'\n", encoding="utf-8")
            binary.chmod(binary.stat().st_mode | stat.S_IEXEC)
            pdf = root / "list.pdf"
            pdf.write_bytes(b"%PDF-1.4 fake")
            # pdftotext_layout looks up PATH only when binary is omitted.
            # coerce_price_list calls that lookup, so put the fake first.
            old = os.environ.get("PATH", "")
            os.environ["PATH"] = str(root) + os.pathsep + old
            try:
                text = coerce_price_list({"path": str(pdf)})
            finally:
                os.environ["PATH"] = old
        self.assertIn("layout text", text or "")
        self.assertEqual(coerce_price_list({"text": "already text"}), "already text")


if __name__ == "__main__":
    unittest.main()
