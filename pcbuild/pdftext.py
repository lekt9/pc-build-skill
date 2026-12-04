"""Turn a price-list PDF into layout text with `pdftotext -layout`."""

from __future__ import annotations

import base64
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any


class PdfTextError(RuntimeError):
    pass


def pdftotext_layout(pdf_path: Path, binary: str | None = None) -> str:
    program = binary or shutil.which("pdftotext")
    if not program:
        raise PdfTextError(
            "pdftotext is not on PATH. Install poppler (Debian/Ubuntu: poppler-utils) "
            "and re-run. The Sim Lim lists are PDFs, not Unbrowse routes."
        )
    proc = subprocess.run(
        [program, "-layout", str(pdf_path), "-"],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise PdfTextError(detail or f"pdftotext exited {proc.returncode}")
    return proc.stdout


def bytes_look_like_pdf(payload: bytes) -> bool:
    return payload.startswith(b"%PDF")


def coerce_price_list(data: Any) -> str | None:
    """Text as returned by Unbrowse, or a PDF path / base64 blob run through pdftotext."""
    if isinstance(data, str):
        stripped = data.lstrip()
        if stripped.startswith("%PDF"):
            return _pdf_bytes_to_text(data.encode("latin1"))
        return data if data.strip() else None
    if isinstance(data, dict):
        path = data.get("path") or data.get("file")
        if isinstance(path, str) and path.lower().endswith(".pdf"):
            return pdftotext_layout(Path(path))
        encoded = data.get("pdf_base64") or data.get("base64")
        if isinstance(encoded, str) and encoded.strip():
            return _pdf_bytes_to_text(base64.b64decode(encoded))
        for key in ("text", "body", "content", "layout"):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                if value.lstrip().startswith("%PDF"):
                    return _pdf_bytes_to_text(value.encode("latin1"))
                return value
    return None


def _pdf_bytes_to_text(payload: bytes) -> str:
    with tempfile.TemporaryDirectory(prefix="pcbuild-pdf-") as directory:
        path = Path(directory) / "list.pdf"
        path.write_bytes(payload)
        return pdftotext_layout(path)
