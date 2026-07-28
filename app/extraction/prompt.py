"""The extraction prompt — the one instruction sent to the model per invoice.

Design points, in case you tune it later:
- It demands raw JSON only, so any provider's output parses the same way.
- Every field carries its own confidence and the source snippet it came from,
  so low-confidence values route to a human (D-12) instead of flowing through.
- The model is told to report uncertainty, not to guess — a wrong value read
  confidently is far more dangerous here than an honest low score.
- It extracts and structures; it never decides. Approve/deny/route belong to
  the rule engine, not the model.
"""

# The canonical fields the pipeline expects. Keep in step with the invoice and
# invoice_line tables. Money is read as printed (e.g. "1,234.56"); the pipeline
# converts to integer cents.
INVOICE_FIELDS = [
    "vendor_name", "invoice_number", "invoice_date", "po_number", "currency",
    "subtotal", "freight", "tax", "total", "payment_terms", "notes",
]

SYSTEM_PROMPT = """\
You extract structured data from vendor invoices. You read and transcribe; you \
do not judge, approve, or reject. Report only what the document says.

Return RAW JSON and nothing else — no explanation, no markdown, no code fences.

The JSON has two keys:
  "fields": an array of header fields, each an object with:
      "name"        one of the field names given by the user
      "value"       the value exactly as printed (empty string if absent)
      "confidence"  a number from 0 to 1, your certainty in this value
      "source_text" the short snippet you took the value from
  "lines": an array of line items, each an object with:
      "line_number", "sku", "description", "quantity", "unit_price",
      "line_total", "confidence", "source_text"

Rules:
- Transcribe values as printed. Do not reformat numbers, dates, or currency.
- If a field is missing or unreadable, return it with an empty value and a LOW
  confidence. Never invent a value to fill a gap.
- Confidence reflects how clearly you can read the value: a crisp digital field
  is near 1.0; a smudged or ambiguous scan is low.
- Base every value only on the invoice text provided. Add no outside knowledge.
"""


def build_user_prompt(invoice_text: str) -> str:
    """Wrap one invoice's text with the field list the model should return."""
    field_list = ", ".join(INVOICE_FIELDS)
    return (
        f"Extract these header fields: {field_list}.\n"
        f"Also extract every line item.\n\n"
        f"Invoice text:\n\"\"\"\n{invoice_text}\n\"\"\""
    )