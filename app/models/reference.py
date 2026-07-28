"""Reference tables — seeded from the ERP extract, read by the application.

Money is stored in integer cents (D-18). Dates and timestamps are ISO 8601
text (dates as YYYY-MM-DD, timestamps in UTC). Booleans are integers, 0 or 1.
Table names are singular and lower_snake_case.
"""
from sqlalchemy import (
    CheckConstraint, Column, Float, ForeignKey, Index, Integer, String,
    UniqueConstraint,
)

from app.database import Base

# The ten roles the policy recognises. The approval bands map onto five of them.
ROLES = (
    "ap_specialist", "ap_manager", "purchasing_supervisor", "department_manager",
    "operations_director", "finance_specialist", "receiving_clerk",
    "finance_director", "controller", "cfo",
)


class Department(Base):
    __tablename__ = "department"
    id = Column(Integer, primary_key=True)
    code = Column(String, nullable=False, unique=True)
    name = Column(String, nullable=False)


class AppUser(Base):
    __tablename__ = "app_user"
    id = Column(Integer, primary_key=True)
    username = Column(String, nullable=False, unique=True)
    full_name = Column(String, nullable=False)
    email = Column(String, nullable=False)
    password_hash = Column(String, nullable=False)  # bcrypt hash, never plain text
    role = Column(String, nullable=False)
    authority_limit_cents = Column(Integer)  # empty for non-approvers
    department_id = Column(Integer, ForeignKey("department.id"))
    is_active = Column(Integer, nullable=False, default=1)
    __table_args__ = (
        CheckConstraint(
            "role IN ('ap_specialist','ap_manager','purchasing_supervisor',"
            "'department_manager','operations_director','finance_specialist',"
            "'receiving_clerk','finance_director','controller','cfo')",
            name="ck_app_user_role",
        ),
    )


class Vendor(Base):
    __tablename__ = "vendor"
    id = Column(Integer, primary_key=True)
    vendor_code = Column(String, nullable=False, unique=True)
    name = Column(String, nullable=False)
    email = Column(String)  # return notices (D-17)
    address_line = Column(String)
    city = Column(String)
    country = Column(String, default="US")  # FRD-02 address check
    is_international = Column(Integer, default=0)  # PAY-02, independent of currency (D-07)
    is_approved = Column(Integer, nullable=False, default=1)  # VEN-01
    onboarded_on = Column(String, nullable=False)  # VEN-02, the six-month rule
    payment_terms = Column(String)  # overrides PAY-01 and PAY-02
    bank_account_hash = Column(String)  # compared for change detection, never shown


class VendorBankChange(Base):
    __tablename__ = "vendor_bank_change"
    id = Column(Integer, primary_key=True)
    vendor_id = Column(Integer, ForeignKey("vendor.id"), nullable=False)
    changed_on = Column(String, nullable=False)  # FRD-01, the 30-day window
    note = Column(String)
    __table_args__ = (
        Index("ix_vendor_bank_change_vendor_changed", "vendor_id", "changed_on"),
    )


class Contract(Base):
    __tablename__ = "contract"
    id = Column(Integer, primary_key=True)
    vendor_id = Column(Integer, ForeignKey("vendor.id"), nullable=False)
    contract_no = Column(String, nullable=False, unique=True)
    starts_on = Column(String, nullable=False)
    ends_on = Column(String, nullable=False)  # VEN-03 expiry
    is_active = Column(Integer, default=1)


class ContractPrice(Base):
    __tablename__ = "contract_price"
    id = Column(Integer, primary_key=True)
    contract_id = Column(Integer, ForeignKey("contract.id"), nullable=False)
    sku = Column(String, nullable=False)
    description = Column(String)
    unit_price_cents = Column(Integer, nullable=False)  # VAR-01 to VAR-03
    __table_args__ = (
        UniqueConstraint("contract_id", "sku", name="uq_contract_price_sku"),
        CheckConstraint("unit_price_cents >= 0", name="ck_contract_price_nonneg"),
    )


class Budget(Base):
    __tablename__ = "budget"
    id = Column(Integer, primary_key=True)
    department_id = Column(Integer, ForeignKey("department.id"), nullable=False)
    fiscal_year = Column(Integer, nullable=False)  # annual periods (D-03)
    amount_budgeted_cents = Column(Integer, nullable=False)  # BUD-01
    amount_committed_cents = Column(Integer, nullable=False, default=0)  # rises on approval
    __table_args__ = (
        UniqueConstraint("department_id", "fiscal_year", name="uq_budget_dept_year"),
        CheckConstraint("amount_budgeted_cents >= 0", name="ck_budget_nonneg"),
    )


class PurchaseOrder(Base):
    __tablename__ = "purchase_order"
    id = Column(Integer, primary_key=True)
    po_number = Column(String, nullable=False, unique=True)  # MAT-01
    vendor_id = Column(Integer, ForeignKey("vendor.id"), nullable=False)
    department_id = Column(Integer, ForeignKey("department.id"), nullable=False)
    issued_on = Column(String, nullable=False)
    total_cents = Column(Integer, nullable=False)  # VAR-04, VAR-07
    is_approved = Column(Integer, default=1)  # MAT-02
    __table_args__ = (
        Index("ix_purchase_order_vendor", "vendor_id"),
        CheckConstraint("total_cents >= 0", name="ck_po_total_nonneg"),
    )


class PurchaseOrderLine(Base):
    __tablename__ = "purchase_order_line"
    id = Column(Integer, primary_key=True)
    purchase_order_id = Column(Integer, ForeignKey("purchase_order.id"), nullable=False)
    line_number = Column(Integer, nullable=False)
    sku = Column(String)
    description = Column(String, nullable=False)
    quantity = Column(Float, nullable=False)  # MAT-05
    unit_price_cents = Column(Integer, nullable=False)  # VAR-01 to VAR-03
    __table_args__ = (
        UniqueConstraint("purchase_order_id", "line_number", name="uq_po_line_number"),
        CheckConstraint("quantity > 0", name="ck_po_line_qty_pos"),
        CheckConstraint("unit_price_cents >= 0", name="ck_po_line_price_nonneg"),
    )


class ReceivingReport(Base):
    __tablename__ = "receiving_report"
    id = Column(Integer, primary_key=True)
    report_number = Column(String, nullable=False, unique=True)
    # One order per report (D-16).
    purchase_order_id = Column(Integer, ForeignKey("purchase_order.id"), nullable=False)  # MAT-03
    received_on = Column(String, nullable=False)  # VAL-05, the 180-day clock (D-02)
    is_partial = Column(Integer, default=0)  # MAT-04
    has_damage = Column(Integer, default=0)  # MAT-07
    __table_args__ = (
        Index("ix_receiving_report_po", "purchase_order_id"),
    )


class ReceivingReportLine(Base):
    __tablename__ = "receiving_report_line"
    id = Column(Integer, primary_key=True)
    receiving_report_id = Column(Integer, ForeignKey("receiving_report.id"), nullable=False)
    line_number = Column(Integer, nullable=False)
    sku = Column(String)
    quantity_received = Column(Float, nullable=False)  # MAT-05
    __table_args__ = (
        UniqueConstraint("receiving_report_id", "line_number", name="uq_rr_line_number"),
        CheckConstraint("quantity_received >= 0", name="ck_rr_line_qty_nonneg"),
    )


class Rule(Base):
    __tablename__ = "rule"
    code = Column(String, primary_key=True)  # e.g. VAL-01, FRD-03
    category = Column(String, nullable=False)
    description = Column(String, nullable=False)
    outcome = Column(String, nullable=False)  # the state produced when the rule fires
    stage = Column(Integer, nullable=False)  # 1 to 9
    is_active = Column(Integer, nullable=False, default=1)  # deactivated, never deleted
    parameters = Column(String)  # thresholds as JSON, tunable without code change
    __table_args__ = (
        CheckConstraint("stage BETWEEN 1 AND 9", name="ck_rule_stage"),
    )