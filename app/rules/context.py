"""RuleContext — one invoice plus all the data its rules need, loaded once.

Rather than have thirty rules each run their own queries, the engine builds one
context per invoice: the invoice and its lines, the resolved vendor and PO, the
receiving reports, the contract prices, the department budget, the vendor's
recent banking changes, and its recent invoices. Rules then read plain fields
and helpers, which keeps each rule short and easy to follow.
"""
from __future__ import annotations

import datetime

from app.models.operational import Invoice, InvoiceLine
from app.models.reference import (
    Budget, Contract, ContractPrice, PurchaseOrder, PurchaseOrderLine,
    ReceivingReport, ReceivingReportLine, Vendor, VendorBankChange,
)

# Statuses that still count as a live prior invoice (for duplicate/structuring).
_LIVE = ("auto_approved", "pending_approval", "pending_budget", "approved", "evaluating")


def _parse_dt(value: str | None) -> datetime.datetime | None:
    if not value:
        return None
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _parse_date(value: str | None) -> datetime.date | None:
    if not value:
        return None
    try:
        return datetime.date.fromisoformat(value[:10])
    except ValueError:
        return None


class RuleContext:
    def __init__(self, session, invoice: Invoice):
        self.session = session
        self.invoice = invoice

        self.lines = (
            session.query(InvoiceLine)
            .filter(InvoiceLine.invoice_id == invoice.id)
            .order_by(InvoiceLine.line_number)
            .all()
        )

        self.vendor = session.get(Vendor, invoice.vendor_id) if invoice.vendor_id else None

        self.purchase_order = (
            session.get(PurchaseOrder, invoice.purchase_order_id)
            if invoice.purchase_order_id else None
        )
        self.po_lines = []
        self.receiving_reports = []
        self.receiving_lines = []
        if self.purchase_order:
            self.po_lines = (
                session.query(PurchaseOrderLine)
                .filter(PurchaseOrderLine.purchase_order_id == self.purchase_order.id)
                .all()
            )
            self.receiving_reports = (
                session.query(ReceivingReport)
                .filter(ReceivingReport.purchase_order_id == self.purchase_order.id)
                .all()
            )
            report_ids = [r.id for r in self.receiving_reports]
            if report_ids:
                self.receiving_lines = (
                    session.query(ReceivingReportLine)
                    .filter(ReceivingReportLine.receiving_report_id.in_(report_ids))
                    .all()
                )

        # Active contract prices for this vendor, keyed by SKU.
        self.contract_prices: dict[str, int] = {}
        self.contract = None
        if self.vendor:
            self.contract = (
                session.query(Contract)
                .filter(Contract.vendor_id == self.vendor.id, Contract.is_active == 1)
                .first()
            )
            if self.contract:
                prices = (
                    session.query(ContractPrice)
                    .filter(ContractPrice.contract_id == self.contract.id)
                    .all()
                )
                self.contract_prices = {p.sku: p.unit_price_cents for p in prices}

        # Department budget for the PO's department, current fiscal year.
        self.budget = None
        received = _parse_dt(invoice.received_at)
        fiscal_year = received.year if received else datetime.date.today().year
        if self.purchase_order:
            self.budget = (
                session.query(Budget)
                .filter(
                    Budget.department_id == self.purchase_order.department_id,
                    Budget.fiscal_year == fiscal_year,
                )
                .first()
            )

        # Recent banking changes for the vendor.
        self.bank_changes = []
        if self.vendor:
            self.bank_changes = (
                session.query(VendorBankChange)
                .filter(VendorBankChange.vendor_id == self.vendor.id)
                .all()
            )

        # Other live invoices from the same vendor (duplicates, structuring).
        self.recent_vendor_invoices: list[Invoice] = []
        if self.vendor:
            self.recent_vendor_invoices = (
                session.query(Invoice)
                .filter(
                    Invoice.vendor_id == self.vendor.id,
                    Invoice.id != invoice.id,
                    Invoice.status.in_(_LIVE + ("denied",)),
                )
                .all()
            )

    # --- parsed dates -------------------------------------------------------
    @property
    def received_at(self) -> datetime.datetime | None:
        return _parse_dt(self.invoice.received_at)

    @property
    def invoice_date(self) -> datetime.date | None:
        return _parse_date(self.invoice.invoice_date)

    # --- lookups rules lean on ---------------------------------------------
    def received_quantity(self, sku: str) -> float:
        """Total quantity received for a SKU across the PO's receiving reports."""
        return sum(l.quantity_received for l in self.receiving_lines if l.sku == sku)

    def po_unit_price(self, sku: str) -> int | None:
        for line in self.po_lines:
            if line.sku == sku:
                return line.unit_price_cents
        return None

    def contract_price(self, sku: str) -> int | None:
        return self.contract_prices.get(sku)

    def days_since_received(self, when: datetime.date | None) -> int | None:
        """Whole days between a date and this invoice's receipt."""
        received = self.received_at
        if not when or not received:
            return None
        return (received.date() - when).days