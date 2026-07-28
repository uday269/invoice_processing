"""Operational tables — written by the application as invoices move through the pipeline.

invoice_status_history and rule_evaluation are append-only; the guarantee is
enforced by database triggers (see app/db/triggers.py), not by convention.
"""
from sqlalchemy import (
    CheckConstraint, Column, Float, ForeignKey, Index, Integer, String,
    UniqueConstraint,
)

from app.database import Base

# The fifteen states an invoice may hold.
STATUSES = (
    "received", "extracting", "needs_review", "extraction_failed", "evaluating",
    "auto_approved", "pending_approval", "pending_budget", "manual_review",
    "warehouse_check", "escalated", "approved", "denied", "returned_to_vendor",
    "voided",
)

_STATUS_LIST = ",".join(f"'{s}'" for s in STATUSES)


class Invoice(Base):
    __tablename__ = "invoice"
    id = Column(Integer, primary_key=True)
    # Empty until the vendor resolves; VEN-01 then denies it.
    vendor_id = Column(Integer, ForeignKey("vendor.id"))
    # Empty is a denial under MAT-01, not a load failure.
    purchase_order_id = Column(Integer, ForeignKey("purchase_order.id"))
    invoice_number = Column(String, nullable=False)
    invoice_date = Column(String)
    currency = Column(String, default="USD")  # VAL-04
    subtotal_cents = Column(Integer)  # VAL-02 reconciles these four
    freight_cents = Column(Integer)
    tax_cents = Column(Integer)
    total_cents = Column(Integer)
    payment_terms = Column(String)  # as printed on the invoice
    discount_percent = Column(Float)  # parsed from the notes
    discount_deadline = Column(String)  # derived; drives PAY-03
    notes_raw = Column(String)  # free text exactly as read
    status = Column(String, nullable=False)
    assigned_to = Column(Integer, ForeignKey("app_user.id"))  # current approver or reviewer
    source_file = Column(String, nullable=False)  # path to the stored document
    received_at = Column(String, nullable=False)  # FRD-07 and the processing targets
    created_by = Column(Integer, ForeignKey("app_user.id"))  # separation of duties
    __table_args__ = (
        # Vendor plus invoice number is unique — the structural half of DUP-01.
        UniqueConstraint("vendor_id", "invoice_number", name="uq_invoice_vendor_number"),
        CheckConstraint(f"status IN ({_STATUS_LIST})", name="ck_invoice_status"),
        Index("ix_invoice_status", "status"),
        Index("ix_invoice_assigned_status", "assigned_to", "status"),
        Index("ix_invoice_vendor_date", "vendor_id", "invoice_date"),  # DUP-02
        Index("ix_invoice_received_at", "received_at"),  # aging report
    )


class InvoiceLine(Base):
    __tablename__ = "invoice_line"
    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, ForeignKey("invoice.id"), nullable=False)
    line_number = Column(Integer, nullable=False)
    sku = Column(String)
    description = Column(String)
    quantity = Column(Float)
    unit_price_cents = Column(Integer)
    line_total_cents = Column(Integer)
    line_tax_cents = Column(Integer)
    __table_args__ = (
        UniqueConstraint("invoice_id", "line_number", name="uq_invoice_line_number"),
        Index("ix_invoice_line_invoice", "invoice_id"),
    )


class ExtractedField(Base):
    __tablename__ = "extracted_field"
    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, ForeignKey("invoice.id"), nullable=False)
    field_name = Column(String, nullable=False)  # e.g. total or line[2].unit_price
    value_raw = Column(String)  # exactly as read
    confidence = Column(Float, nullable=False)  # 0 to 1, drives review (D-12)
    source = Column(String, nullable=False)  # pdf_text, ocr, llm, manual
    source_text = Column(String)  # the model's evidence, shown to reviewers
    corrected_value = Column(String)
    corrected_by = Column(Integer, ForeignKey("app_user.id"))
    corrected_at = Column(String)
    __table_args__ = (
        UniqueConstraint("invoice_id", "field_name", name="uq_extracted_field_name"),
        CheckConstraint("confidence BETWEEN 0 AND 1", name="ck_extracted_confidence"),
        CheckConstraint(
            "source IN ('pdf_text','ocr','llm','manual')", name="ck_extracted_source"
        ),
        Index("ix_extracted_field_invoice", "invoice_id"),
    )


class RuleEvaluation(Base):
    """Append-only. One row per rule evaluated against an invoice."""
    __tablename__ = "rule_evaluation"
    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, ForeignKey("invoice.id"), nullable=False)
    rule_code = Column(String, ForeignKey("rule.code"), nullable=False)
    result = Column(String, nullable=False)  # pass, fail, not_applicable
    detail = Column(String)  # e.g. "unit price 4.1% above contract"
    evaluated_at = Column(String, nullable=False)
    __table_args__ = (
        CheckConstraint(
            "result IN ('pass','fail','not_applicable')", name="ck_rule_eval_result"
        ),
        Index("ix_rule_evaluation_invoice", "invoice_id"),
    )


class InvoiceStatusHistory(Base):
    """Append-only. Every state change, with actor and reason."""
    __tablename__ = "invoice_status_history"
    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, ForeignKey("invoice.id"), nullable=False)
    from_status = Column(String)  # empty on the first row
    to_status = Column(String, nullable=False)
    actor_id = Column(Integer, ForeignKey("app_user.id"))  # empty for system actions
    acting_for_id = Column(Integer, ForeignKey("app_user.id"))  # set under delegation (D-09)
    reason = Column(String)  # required on denial, rejection, and override
    rule_code = Column(String, ForeignKey("rule.code"))  # which rule drove the change
    occurred_at = Column(String, nullable=False)
    __table_args__ = (
        Index("ix_invoice_status_history_invoice_time", "invoice_id", "occurred_at"),
    )


class Delegation(Base):
    __tablename__ = "delegation"
    id = Column(Integer, primary_key=True)
    delegator_id = Column(Integer, ForeignKey("app_user.id"), nullable=False)
    delegate_id = Column(Integer, ForeignKey("app_user.id"), nullable=False)
    starts_on = Column(String, nullable=False)
    ends_on = Column(String, nullable=False)
    created_by = Column(Integer, ForeignKey("app_user.id"), nullable=False)
    __table_args__ = (
        CheckConstraint("delegate_id <> delegator_id", name="ck_delegation_distinct"),
        Index("ix_delegation_delegate_window", "delegate_id", "starts_on", "ends_on"),
    )