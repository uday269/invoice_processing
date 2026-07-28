"""Load the synthetic dataset.

Run after init_db:  python -m scripts.seed
Refuses to run twice: if the vendor table is already populated it stops, so a
second run cannot double-insert. Use --reset to drop and rebuild first.
"""
import json
import sys

import bcrypt

from app.database import Base, SessionLocal, engine
from app.db.triggers import apply_append_only_guards
from app.models.operational import Invoice, InvoiceStatusHistory
from app.models.reference import (
    AppUser, Budget, Contract, ContractPrice, Department, PurchaseOrder,
    PurchaseOrderLine, ReceivingReport, ReceivingReportLine, Rule, Vendor,
    VendorBankChange,
)
from scripts import seed_data as data

# One shared development password for every seeded account. Never a real secret;
# documented in .env.example so the demo can sign in.
DEV_PASSWORD = "wasatch-dev"


def _terms_for(is_international, negotiated):
    if negotiated:
        return negotiated
    return "Net 45" if is_international else "Net 30"


def seed(session):
    # Departments, keyed by code for the lookups that follow.
    dept = {}
    for code, name in data.DEPARTMENTS:
        d = Department(code=code, name=name)
        session.add(d)
        dept[code] = d
    session.flush()

    pw = bcrypt.hashpw(DEV_PASSWORD.encode(), bcrypt.gensalt()).decode()
    users = {}
    for username, full_name, role, limit, dept_code in data.USERS:
        u = AppUser(
            username=username, full_name=full_name,
            email=f"{username}@{data.EMAIL_DOMAIN}", password_hash=pw,
            role=role, authority_limit_cents=limit, department_id=dept[dept_code].id,
            is_active=1,
        )
        session.add(u)
        users[username] = u
    session.flush()

    vendors = {}
    for code, name, city, country, intl, onboarded, negotiated in data.VENDORS:
        v = Vendor(
            vendor_code=code, name=name, email=f"ap@{code.lower()}.example",
            city=city, country=country, is_international=intl, is_approved=1,
            onboarded_on=onboarded,
            payment_terms=_terms_for(intl, negotiated),
            bank_account_hash=f"seed-hash-{code}",
        )
        session.add(v)
        vendors[code] = v
    session.flush()

    for code, changed_on, note in data.BANK_CHANGES:
        session.add(VendorBankChange(vendor_id=vendors[code].id, changed_on=changed_on, note=note))

    for contract_no, vcode, starts, ends, prices in data.CONTRACTS:
        c = Contract(vendor_id=vendors[vcode].id, contract_no=contract_no,
                     starts_on=starts, ends_on=ends, is_active=1)
        session.add(c)
        session.flush()
        for sku, desc, cents in prices:
            session.add(ContractPrice(contract_id=c.id, sku=sku, description=desc, unit_price_cents=cents))

    for dept_code, budgeted, committed in data.BUDGETS:
        session.add(Budget(department_id=dept[dept_code].id, fiscal_year=data.FISCAL_YEAR,
                           amount_budgeted_cents=budgeted, amount_committed_cents=committed))

    pos = {}
    for po_number, vcode, dcode, total, lines, rr in data.PURCHASE_ORDERS:
        po = PurchaseOrder(po_number=po_number, vendor_id=vendors[vcode].id,
                           department_id=dept[dcode].id, issued_on="2026-07-01",
                           total_cents=total, is_approved=1)
        session.add(po)
        session.flush()
        pos[po_number] = po
        for ln, sku, desc, qty, price in lines:
            session.add(PurchaseOrderLine(purchase_order_id=po.id, line_number=ln,
                                          sku=sku, description=desc, quantity=qty,
                                          unit_price_cents=price))
        rr_number, received_on, rr_lines = rr
        report = ReceivingReport(report_number=rr_number, purchase_order_id=po.id,
                                 received_on=received_on, is_partial=0, has_damage=0)
        session.add(report)
        session.flush()
        for ln, sku, qty in rr_lines:
            session.add(ReceivingReportLine(receiving_report_id=report.id, line_number=ln,
                                            sku=sku, quantity_received=qty))

    for rule in data.rules():
        session.add(Rule(
            code=rule["code"], category=rule["category"], description=rule["description"],
            outcome=rule["outcome"], stage=rule["stage"],
            parameters=json.dumps(rule["parameters"]) if rule["parameters"] else None,
        ))

    # Historical Redrock invoices that arm FRD-03.
    system_user = users["praman"]
    for number, vcode, po_number, total, inv_date, received_at in data.HISTORICAL_INVOICES:
        inv = Invoice(
            vendor_id=vendors[vcode].id, purchase_order_id=pos[po_number].id,
            invoice_number=number, invoice_date=inv_date, currency="USD",
            total_cents=total, status="approved", source_file=f"seed://historical/{number}",
            received_at=received_at, created_by=system_user.id,
        )
        session.add(inv)
        session.flush()
        session.add(InvoiceStatusHistory(
            invoice_id=inv.id, from_status=None, to_status="approved",
            actor_id=None, reason="Historical record loaded with the seed",
            occurred_at=received_at,
        ))

    session.commit()


def main():
    if "--reset" in sys.argv:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        apply_append_only_guards(engine)

    session = SessionLocal()
    try:
        if session.query(Vendor).count() > 0:
            print("Database already seeded. Use --reset to rebuild.")
            return
        seed(session)
        counts = {
            "departments": session.query(Department).count(),
            "users": session.query(AppUser).count(),
            "vendors": session.query(Vendor).count(),
            "purchase orders": session.query(PurchaseOrder).count(),
            "rules": session.query(Rule).count(),
            "historical invoices": session.query(Invoice).count(),
        }
        print("Seeded:")
        for name, n in counts.items():
            print(f"  {n:>3}  {name}")
    finally:
        session.close()


if __name__ == "__main__":
    main()