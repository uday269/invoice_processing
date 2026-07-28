"""Import every model so metadata is complete before create_all runs."""
from app.models.reference import (  # noqa: F401
    AppUser, Budget, Contract, ContractPrice, Department, PurchaseOrder,
    PurchaseOrderLine, ReceivingReport, ReceivingReportLine, Rule, Vendor,
    VendorBankChange, ROLES,
)
from app.models.operational import (  # noqa: F401
    Delegation, ExtractedField, Invoice, InvoiceLine, InvoiceStatusHistory,
    RuleEvaluation, STATUSES,
)