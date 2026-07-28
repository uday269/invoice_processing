"""Offline extraction provider — no key, no network, fully deterministic.

It reads the invoice text by matching printed labels (Invoice #, Total due, and
so on). A clearly printed value scores high. A required field whose label was
mangled — as happens when a scan comes through OCR — scores low and routes to
review (D-12); an optional field that is simply absent scores high, so a clean
invoice with no note is not sent to a human for no reason. This is both the
default provider for running the repo without a key and the fixed target the
real providers must reproduce.
"""
from __future__ import annotations

import re

from app.extraction.base import ExtractedFieldResult, Extractor

_FOUND = 0.98            # label matched cleanly
_ABSENT_OPTIONAL = 0.95  # optional field legitimately not present
_UNREADABLE = 0.30       # required field whose label could not be read

# Required fields gate the invoice: if unreadable, a human must supply them.
_REQUIRED = {"vendor_name", "invoice_number", "invoice_date", "total"}

_MONEY = r"\$?([\d,]+\.\d{2})"

_HEADER_PATTERNS = {
    "invoice_number": re.compile(r"Invoice #\s*(\S+)"),
    "invoice_date": re.compile(r"Invoice date\s+(\S+)"),
    "po_number": re.compile(r"PO #\s*(\S+)"),
    "payment_terms": re.compile(r"Terms\s+([A-Za-z0-9/ ]+?)\s*$", re.MULTILINE),
    "currency": re.compile(r"Currency\s+([A-Za-z]{3})"),
    "subtotal": re.compile(r"Subtotal\s+" + _MONEY),
    "freight": re.compile(r"Freight\s+" + _MONEY),
    "tax": re.compile(r"Tax\s+" + _MONEY),
    "total": re.compile(r"Total due\s+" + _MONEY),
}

_LINE_ROW = re.compile(
    r"^(?P<desc>.+?)\s+(?P<sku>[A-Z0-9][A-Z0-9\-]+)\s+(?P<qty>\d+)\s+"
    + _MONEY + r"\s+" + _MONEY + r"\s*$"
)


class StubExtractor(Extractor):
    def extract(self, invoice_text: str) -> list[ExtractedFieldResult]:
        results: list[ExtractedFieldResult] = []
        lines = invoice_text.splitlines()

        first = lines[0].strip() if lines else ""
        vendor = re.sub(r"\s+INVOICE\s*$", "", first).strip()
        results.append(_score("vendor_name", vendor, bool(vendor), first))

        for name, pattern in _HEADER_PATTERNS.items():
            match = pattern.search(invoice_text)
            if match:
                results.append(_score(name, match.group(1).strip(), True, match.group(0)))
            else:
                results.append(_score(name, "", False, ""))

        # Notes: only rush/wire/discount language matters (FRD-06, PAY-03).
        note = ""
        for line in lines:
            if re.search(r"\b(wire|rush|urgent|immediately|discount|net \d+ if)\b", line, re.I):
                note = line.strip()
                break
        results.append(_score("notes", note, bool(note), note))

        results.extend(self._extract_lines(lines))
        return results

    def _extract_lines(self, lines: list[str]) -> list[ExtractedFieldResult]:
        out: list[ExtractedFieldResult] = []
        in_table = False
        line_no = 0
        for line in lines:
            if re.match(r"\s*Description\s+SKU\s+Qty", line):
                in_table = True
                continue
            if not in_table:
                continue
            if re.match(r"\s*Subtotal\b", line):
                break
            row = _LINE_ROW.match(line.strip())
            if not row:
                continue
            line_no += 1
            prefix = f"line[{line_no}]"
            src = line.strip()
            out.append(_score(f"{prefix}.description", row.group("desc").strip(), True, src))
            out.append(_score(f"{prefix}.sku", row.group("sku"), True, src))
            out.append(_score(f"{prefix}.quantity", row.group("qty"), True, src))
            out.append(_score(f"{prefix}.unit_price", row.group(4), True, src))
            out.append(_score(f"{prefix}.line_total", row.group(5), True, src))
        return out


def _score(name: str, value: str, matched: bool, source: str) -> ExtractedFieldResult:
    if matched:
        confidence = _FOUND
    elif name in _REQUIRED:
        confidence = _UNREADABLE
    else:
        confidence = _ABSENT_OPTIONAL
    return ExtractedFieldResult(field_name=name, value=value, confidence=confidence, source_text=source)