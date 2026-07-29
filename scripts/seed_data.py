"""The synthetic dataset, as plain data.

This mirrors tests/markdown/sample-data.md. It holds no database code, so the
same definitions seed the application and back the verification checks. Money is
in integer cents; dates are ISO 8601; the fiscal year is 2026.
"""

FISCAL_YEAR = 2026
EMAIL_DOMAIN = "wasatchoutdoor.example"

# (code, name)
DEPARTMENTS = [
    ("MERCH", "Merchandising"),
    ("WHF", "Warehouse & Facilities"),
    ("OPS", "Operations"),
    ("AP", "Accounts Payable"),
    ("FIN", "Finance"),
    ("PUR", "Purchasing"),
    ("EXEC", "Executive"),
]

# Each approver's authority limit equals their band ceiling; non-approvers have none.
USERS = [
    ("praman", "Priya Raman", "ap_specialist", None, "AP"),
    ("jkettles", "Jordan Kettles", "ap_specialist", None, "AP"),
    ("mellison", "Marcus Ellison", "ap_manager", None, "AP"),
    ("sdevereaux", "Sam Devereaux", "finance_specialist", None, "FIN"),
    ("omarsh", "Owen Marsh", "receiving_clerk", None, "WHF"),
    ("nfoss", "Nathan Foss", "purchasing_supervisor", 249999, "PUR"),
    ("tberger", "Tom Berger", "department_manager", 1000000, "WHF"),
    ("lortiz", "Lena Ortiz", "department_manager", 1000000, "MERCH"),
    ("kvasquez", "Karen Vasquez", "operations_director", 5000000, "OPS"),
    ("dashby", "David Ashby", "finance_director", 10000000, "FIN"),
    ("glindberg", "Grace Lindberg", "cfo", None, "EXEC"),  # unlimited (EXC-01)
    ("dwhitcomb", "Dana Whitcomb", "controller", None, "FIN"),
]

# vendor_code, name, city, country, is_international, onboarded_on, payment_terms
VENDORS = [
    ("V-1001", "Alpine Peak Equipment", "Boulder, CO", "US", 0, "2023-02-15", None),
    ("V-1002", "Summit Outdoor Imports", "Vancouver, BC", "CA", 1, "2023-05-20", None),
    ("V-1003", "Mountain Trail Gear", "Bend, OR", "US", 0, "2022-11-03", "2/10 Net 30"),
    ("V-1004", "Cascade Rope & Hardware", "Leavenworth, WA", "US", 0, "2023-01-10", None),
    ("V-1005", "Glacier Gear Co.", "Bozeman, MT", "US", 0, "2022-09-28", None),
    ("V-1006", "Nordic Ski Supply", "Calgary, AB", "CA", 1, "2023-08-12", None),
    ("V-1007", "Basecamp Textiles", "Manchester", "GB", 1, "2023-03-30", None),
    ("V-1008", "Wasatch Freight Lines", "Salt Lake City, UT", "US", 0, "2022-06-01", None),
    ("V-1009", "Redrock Fixtures & Supply", "St. George, UT", "US", 0, "2023-04-18", None),
    ("V-1010", "Timberline Packs", "Portland, OR", "US", 0, "2023-07-22", None),
]

# vendor_code, changed_on, note  — arms FRD-01
BANK_CHANGES = [
    ("V-1007", "2026-07-10", "Bank account number updated via emailed request"),
]

# contract_no, vendor_code, starts_on, ends_on, [(sku, description, unit_price_cents)]
CONTRACTS = [
    ("C-1001", "V-1001", "2025-01-01", "2026-12-31",
     [("TNT-4P", "4-Person Backpacking Tent", 12300)]),
    ("C-1003", "V-1003", "2025-01-01", "2026-12-31",
     [("SNW-25", '25" Snowshoe Pair', 8900),
      ("__FREIGHT_CAP__", "Agreed freight cap", 15000)]),  # $150 freight cap (VAR-05)
    ("C-1004", "V-1004", "2025-01-01", "2026-12-31",
     [("ROP-60", "60 m Dynamic Climbing Rope", 14500)]),
    ("C-1005", "V-1005", "2025-01-01", "2026-12-31",
     [("AXE-STD", "Standard Ice Axe", 7800)]),
    ("C-1009", "V-1009", "2025-01-01", "2026-12-31",
     [("FIX-SHELF", "Steel Shelving Unit", 21000)]),
]

# department_code, budgeted_cents, committed_cents  (Operations is near-exhausted)
BUDGETS = [
    ("MERCH", 240000000, 118000000),
    ("WHF", 60000000, 41000000),
    ("OPS", 30000000, 29500000),  # $5,000 available -> arms BUD-01
]

# po_number, vendor_code, dept_code, total_cents, [lines], (rr_number, received_on, [rr_lines])
# line: (line_number, sku, description, quantity, unit_price_cents)
# rr_line: (line_number, sku, quantity_received)
PURCHASE_ORDERS = [
    ("PO-8801", "V-1001", "MERCH", 78000,
     [(1, "TNT-4P", "4-Person Backpacking Tent", 6, 12300)],
     ("RR-8801", "2026-07-05", [(1, "TNT-4P", 6)])),
    ("PO-8802", "V-1001", "MERCH", 1845000,
     [(1, "TNT-4P", "4-Person Backpacking Tent", 150, 12300)],
     ("RR-8802", "2026-07-08", [(1, "TNT-4P", 150)])),
    ("PO-8803", "V-1003", "MERCH", 825000,
     [(1, "SNW-25", '25" Snowshoe Pair', 80, 8900),
      (2, "TRK-2", "Trekking Pole Set", 20, 4500)],
     ("RR-8803", "2026-07-07", [(1, "SNW-25", 80), (2, "TRK-2", 20)])),
    ("PO-8804", "V-1004", "MERCH", 185000,
     [(1, "ROP-60", "60 m Dynamic Climbing Rope", 10, 14500),
      (2, "HAR-STD", "Climbing Harness", 8, 4000)],
     ("RR-8804", "2026-07-06", [(1, "ROP-60", 10), (2, "HAR-STD", 8)])),
    ("PO-8805", "V-1005", "MERCH", 7200000,
     [(1, "AXE-STD", "Standard Ice Axe", 800, 7800),
      (2, "CRP-12", "Crampon Set", 200, 4500)],
     ("RR-8805", "2026-07-09", [(1, "AXE-STD", 800), (2, "CRP-12", 200)])),
    ("PO-8806", "V-1006", "MERCH", 12800000,
     [(1, "SKI-AL", "Alpine Ski Set", 400, 31000),
      (2, "POL-2", "Ski Pole Set", 100, 3000)],
     ("RR-8806", "2026-07-10", [(1, "SKI-AL", 400), (2, "POL-2", 100)])),
    # PO price is the contracted $78.00; INV-2611 bills $84.24 -> 8% over (VAR).
    ("PO-8807", "V-1005", "MERCH", 420000,
     [(1, "AXE-STD", "Standard Ice Axe", 52, 7800)],
     ("RR-8807", "2026-07-14", [(1, "AXE-STD", 52)])),
    ("PO-8808", "V-1007", "MERCH", 640000,
     [(1, "FLC-PO", "Fleece Pullover", 200, 3000)],
     ("RR-8808", "2026-07-15", [(1, "FLC-PO", 200)])),
    ("PO-8809", "V-1009", "WHF", 940000,
     [(1, "FIX-SHELF", "Steel Shelving Unit", 42, 21000)],
     ("RR-8809", "2026-07-16", [(1, "FIX-SHELF", 42)])),
    ("PO-8810", "V-1009", "WHF", 960000,
     [(1, "FIX-SHELF", "Steel Shelving Unit", 44, 21000)],
     ("RR-8810", "2026-06-24", [(1, "FIX-SHELF", 44)])),
    ("PO-8811", "V-1009", "WHF", 980000,
     [(1, "FIX-SHELF", "Steel Shelving Unit", 45, 21000)],
     ("RR-8811", "2026-07-04", [(1, "FIX-SHELF", 45)])),
    ("PO-8812", "V-1008", "OPS", 950000,
     [(1, "FRT-LTL", "LTL Freight - June consolidated shipments", 1, 900000),
      (2, "FRT-FUEL", "Fuel Surcharge", 1, 40000)],
     ("RR-8812", "2026-07-19", [(1, "FRT-LTL", 1), (2, "FRT-FUEL", 1)])),
    ("PO-8813", "V-1003", "MERCH", 825000,
     [(1, "SNW-25", '25" Snowshoe Pair', 80, 8900),
      (2, "TRK-2", "Trekking Pole Set", 16, 5500)],
     ("RR-8813", "2026-07-12", [(1, "SNW-25", 80), (2, "TRK-2", 16)])),
    ("PO-8814", "V-1006", "MERCH", 590000,
     [(1, "JKT-INS", "Insulated Ski Jacket", 40, 13500)],
     ("RR-8814", "2026-07-13", [(1, "JKT-INS", 40)])),
    ("PO-8815", "V-1010", "MERCH", 210000,
     [(1, "PACK-DAY", "Trail Daypack", 60, 3200)],
     ("RR-8815", "2026-07-17", [(1, "PACK-DAY", 60)])),
]

# Two already-approved invoices within the prior 30 days. With INV-2613 they make
# three Redrock invoices, each 90-100% of the $10,000 Band 2 ceiling -> FRD-03.
# invoice_number, vendor_code, po_number, total_cents, invoice_date, received_at
HISTORICAL_INVOICES = [
    ("RF-9010", "V-1009", "PO-8810", 960000, "2026-06-24", "2026-06-25T14:30:00Z"),
    ("RF-9021", "V-1009", "PO-8811", 980000, "2026-07-04", "2026-07-05T14:30:00Z"),
]

# ---- Rule catalogue (50 rules) -------------------------------------------
# (code, description, outcome, parameters). Category and stage derive from the
# prefix. Parameters hold the tunable thresholds and are stored as JSON.
_CATEGORY = {
    "VAL": ("completeness", 1), "DUP": ("duplicate", 2), "FRD": ("fraud", 3),
    "VEN": ("vendor", 4), "MAT": ("match", 5), "VAR": ("variance", 6),
    "BUD": ("budget", 7), "AUTO": ("auto_approval", 8), "APR": ("routing", 9),
    "PAY": ("payment_terms", 9), "EXC": ("exception", 9),
}

_RULES = [
    ("VAL-01", "Required fields missing", "returned_to_vendor", None),
    ("VAL-02", "Line totals plus freight plus tax do not reconcile to the invoice total", "manual_review", {"tolerance_cents": 1}),
    ("VAL-03", "Invoice date is in the future", "manual_review", None),
    ("VAL-04", "Currency is not USD", "manual_review", {"required_currency": "USD"}),
    ("VAL-05", "Submitted more than 180 days after receipt", "denied", {"max_age_days": 180}),
    ("DUP-01", "Vendor and invoice number already exist", "denied", None),
    ("DUP-02", "Same vendor and total within 7 days, different number", "manual_review", {"window_days": 7}),
    ("FRD-01", "Vendor banking details changed within 30 days", "escalated", {"window_days": 30}),
    ("FRD-02", "Invoice address does not match the vendor record", "escalated", None),
    ("FRD-03", "Three or more invoices in 30 days, each 90-100% of a band ceiling", "escalated", {"window_days": 30, "min_count": 3, "band_low_pct": 90, "band_high_pct": 100}),
    ("FRD-04", "Round-number total with no supporting line detail", "escalated", None),
    ("FRD-05", "Unit price more than 25% above the last purchase", "escalated", {"above_last_pct": 25}),
    ("FRD-06", "Notes request rush payment or wire transfer", "escalated", None),
    ("FRD-07", "Received outside business hours or on a weekend", "flag", None),
    ("VEN-01", "Vendor not on the approved list", "denied", None),
    ("VEN-02", "Vendor added less than 6 months ago", "manual_review", {"min_age_months": 6}),
    ("VEN-03", "Vendor contract expired or invalid", "denied", None),
    ("MAT-01", "No PO number, or PO not found", "denied", None),
    ("MAT-02", "PO exists but is not approved", "denied", None),
    ("MAT-03", "No receiving report", "denied", None),
    ("MAT-04", "Receiving report shows a partial shipment", "manual_review", None),
    ("MAT-05", "Invoiced quantity exceeds received quantity", "warehouse_check", None),
    ("MAT-06", "Invoice references more than one PO", "manual_review", None),
    ("MAT-07", "Receiving report notes damaged goods", "manual_review", None),
    ("MAT-08", "Purchase not authorised against any PO or contract", "denied", None),
    ("VAR-01", "Unit price variance below 2%", "pass", {"max_pct": 2}),
    ("VAR-02", "Unit price variance between 2% and 5%", "manual_review", {"low_pct": 2, "high_pct": 5}),
    ("VAR-03", "Unit price variance above 5%", "denied", {"above_pct": 5}),
    ("VAR-04", "Invoice total more than 5% above the PO total", "denied", {"above_po_pct": 5}),
    ("VAR-05", "Freight charges exceed the purchase agreement", "manual_review", None),
    ("VAR-06", "Credit memo included on the invoice", "manual_review", None),
    ("VAR-07", "Invoice total more than 5% below the PO total", "manual_review", {"below_po_pct": 5}),
    ("BUD-01", "Department budget insufficient for the invoice total", "pending_budget", None),
    ("AUTO-01", "All auto-approval conditions met", "auto_approved", {"max_total_cents": 100000, "max_variance_pct": 2}),
    ("APR-01", "Total up to $2,499.99", "pending_approval", {"max_cents": 249999}),
    ("APR-02", "Total $2,500.00 to $10,000.00", "pending_approval", {"min_cents": 250000, "max_cents": 1000000}),
    ("APR-03", "Total $10,000.01 to $50,000.00", "pending_approval", {"min_cents": 1000001, "max_cents": 5000000}),
    ("APR-04", "Total $50,000.01 to $100,000.00", "pending_approval", {"min_cents": 5000001, "max_cents": 10000000}),
    ("APR-05", "Total $100,000.01 and above", "pending_approval", {"min_cents": 10000001}),
    ("APR-06", "Required approver has not responded", "pending_approval", None),
    ("APR-07", "Entering user cannot be the approver", "pending_approval", None),
    ("APR-08", "No response after 3 business days", "reminder", {"business_days": 3}),
    ("APR-09", "No response after 5 business days", "escalated", {"business_days": 5}),
    ("APR-10", "Approver absent with a recorded delegation", "pending_approval", None),
    ("PAY-01", "Domestic vendor, no negotiated terms", "net_30", {"terms": "Net 30"}),
    ("PAY-02", "International vendor, no negotiated terms", "net_45", {"terms": "Net 45"}),
    ("PAY-03", "Early-payment discount offered in the notes", "discount_flag", None),
    ("PAY-04", "Negotiated terms on the vendor record", "terms_override", None),
    ("PAY-05", "International vendor invoicing in USD", "net_45", {"terms": "Net 45"}),
    ("EXC-01", "Denied invoice overridden with written CFO approval", "approved", None),
]


def rules():
    """Yield rule rows with category and stage filled in from the code prefix."""
    for code, description, outcome, params in _RULES:
        prefix = code.split("-")[0]
        category, stage = _CATEGORY[prefix]
        yield {
            "code": code, "category": category, "description": description,
            "outcome": outcome, "stage": stage, "parameters": params,
        }