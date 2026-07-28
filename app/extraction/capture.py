"""Text capture — turn a PDF into plain text for the extractor.

Digital invoices have a text layer: pdfplumber reads it directly, which is fast
and accurate. Scanned invoices are images with no text layer; those fall back to
OCR (Tesseract). The source is returned alongside the text because it feeds the
extracted_field.source column and explains why a scan tends to score lower.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# Below this many characters, a PDF's text layer is treated as absent -> OCR.
_MIN_TEXT_CHARS = 40


@dataclass
class CaptureResult:
    text: str
    source: str  # "pdf_text" or "ocr"


def capture_text(pdf_path: str | Path) -> CaptureResult:
    """Read a PDF's text, using OCR only when no text layer is present.

    Raises FileNotFoundError if the path is missing and ValueError if neither
    method yields usable text (the pipeline turns that into extraction_failed).
    """
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(path)

    text = _read_text_layer(path)
    if len(text.strip()) >= _MIN_TEXT_CHARS:
        return CaptureResult(text=text, source="pdf_text")

    ocr_text = _read_with_ocr(path)
    if len(ocr_text.strip()) >= _MIN_TEXT_CHARS:
        return CaptureResult(text=ocr_text, source="ocr")

    raise ValueError(f"No usable text could be read from {path.name}")


def _read_text_layer(path: Path) -> str:
    import pdfplumber

    parts: list[str] = []
    with pdfplumber.open(str(path)) as pdf:
        for page in pdf.pages:
            parts.append(page.extract_text() or "")
    return "\n".join(parts)


def _read_with_ocr(path: Path) -> str:
    import pdf2image
    import pytesseract

    parts: list[str] = []
    # 200 dpi balances OCR accuracy against speed for typical invoices.
    for image in pdf2image.convert_from_path(str(path), dpi=200):
        parts.append(pytesseract.image_to_string(image))
    return "\n".join(parts)