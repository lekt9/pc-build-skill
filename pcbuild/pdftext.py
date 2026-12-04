"""Turn a price-list PDF into layout text with `pdftotext -layout`."""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


class PdfTextError(RuntimeError):
    pass


def find_pdftotext(binary: str | None = None) -> str | None:
    if binary:
        return binary
    env = os.environ.get("PDFTOTEXT")
    if env and Path(env).is_file():
        return env
    which = shutil.which("pdftotext")
    if which:
        return which
    # User-local conda-forge prefix used when poppler is not on PATH.
    local = Path(__file__).resolve().parent.parent / ".deps" / "bin" / "pdftotext"
    if local.is_file():
        return str(local)
    return None


def pdftotext_layout(pdf_path: Path, binary: str | None = None) -> str:
    program = find_pdftotext(binary)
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


def is_file_refusal(error: str | None) -> bool:
    if not error:
        return False
    text = error.lower()
    return "fetch it as a file" in text or "answers with a file" in text


def fetch_published_pdf(url: str, timeout: int = 60) -> str:
    """Download a shop's published price-list file and run pdftotext -layout.

    Unbrowse refuses these URLs (they are files, not pages or routes) and
    tells the caller to fetch them as a file.
    """
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "pcbuild-skill/0.1 (price list download)",
            "Accept": "application/pdf,*/*",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise PdfTextError(f"could not download {url}: {exc}") from exc
    if not bytes_look_like_pdf(payload):
        raise PdfTextError(f"{url} did not return a PDF ({len(payload)} bytes)")
    return _pdf_bytes_to_text(payload)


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
