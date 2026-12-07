"""Company-scoped receivables evidence, snapshots and decision history."""

from collections import defaultdict
from datetime import date
import re
from uuid import UUID, uuid5, NAMESPACE_URL

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.db.models import Customer, ImportBatch, Invoice, QualityRun, Receipt, ReceivableDecision, ReceivableOpportunity
from app.receivables_rules import InvoiceInput, MovementInput, Source, analyze_receivables


def _origin(record, batches):
    batch = batches.get(record.import_id)
    return Source(batch.filename if batch else None, batch.sheet if batch else None, record.source_row, record.source_reference)


def _date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _cents(fields):
    raw = fields.get("amount_cents") or fields.get("amount_brl")
    if isinstance(raw, str) and re.fullmatch(r"-?[0-9]{1,19}", raw):
        return str(int(raw))
    return None


def _same_duplicate(fields, invoice, customer_reference, receipt, receipt_by_id, category):
    if category != "duplicidade":
        return False
    if receipt is not None:
        original = receipt_by_id.get(receipt.reversal_of_id)
        return (
            receipt.invoice_id == invoice.id and str(receipt.amount_cents) == _cents(fields)
            and receipt.currency == fields.get("currency") and receipt.received_on == _date(fields.get("transaction_date"))
            and receipt.movement_kind == (fields.get("movement_kind") or "receipt")
            and (original.source_reference if original else None)
            == (f"import:receipt:{fields['reversal_of']}" if fields.get("reversal_of") else None)
        )
    return (
        fields.get("record_type") == "receivable_invoice" and str(invoice.amount_cents) == _cents(fields)
        and invoice.issued_on == _date(fields.get("transaction_date"))
        and invoice.due_on == _date(fields.get("due_date")) and invoice.currency == fields.get("currency")
        and customer_reference == fields.get("counterparty_reference")
        and invoice.receivable_status == (fields.get("invoice_status") or "unknown")
        and invoice.cancelled_on == _date(fields.get("cancelled_on"))
    )


def _quality(session, company_id, reference_date, invoices_by_number, receipts):
    blockers = defaultdict(list)
    warnings = defaultdict(list)
    reviews = []
    receipt_by_id = {receipt.id: receipt for receipt in receipts}
    receipts_by_reference = {receipt.source_reference: receipt for receipt in receipts}
    runs = session.execute(select(
        QualityRun.id, QualityRun.source_reference, QualityRun.filename,
        QualityRun.sheet, QualityRun.rows, QualityRun.problems,
    ).where(QualityRun.company_id == company_id).order_by(QualityRun.id).execution_options(yield_per=20))
    for run in runs:
        problems_by_line = defaultdict(list)
        for problem in run.problems:
            problems_by_line[problem["line"]].append(problem)
        for row in run.rows:
            fields = row["normalized"]
            kind = fields.get("record_type")
            if kind in ("payable_invoice", "payment"):
                continue
            row_date = _date(fields.get("transaction_date"))
            if row_date is not None and row_date > reference_date:
                continue
            reference = fields.get("reference")
            document = reference if kind == "receivable_invoice" else fields.get("invoice_reference")
            linked = invoices_by_number.get(document, ())
            invoice, customer, customer_reference = linked[0] if len(linked) == 1 else (None, None, None)
            problems = problems_by_line[row["line"]]
            if row["accepted"]:
                if invoice is not None:
                    origin = f"{run.filename}, linha {row['line']}"
                    for problem in problems:
                        if problem["severity"] in {"critical", "high"}:
                            blockers[invoice.id].append(f"{origin} · {problem['reason']}")
                        elif problem["severity"] == "medium":
                            warnings[invoice.id].append(f"{origin} · {problem['reason']}")
                continue

            reason = "Linha rejeitada na importação. Confira a origem e os vínculos na Central de Qualidade."
            reviews.append({
                "invoice_id": str(invoice.id) if invoice else None, "customer": customer,
                "document": document or reference, "currency": fields.get("currency"), "reason": reason,
                "quality_run_id": str(run.id), "evidence": [{
                    "kind": "rejected_import", "record_id": None, "filename": run.filename, "sheet": run.sheet,
                    "line": row["line"], "reference": reference or run.source_reference,
                    "transaction_date": row_date.isoformat() if row_date else None, "amount_cents": _cents(fields),
                    "currency": fields.get("currency"), "reversal_of_id": None,
                }],
            })
            if invoice is not None:
                receipt = receipts_by_reference.get(f"import:receipt:{reference}") if kind == "receipt" else None
                duplicate = any(_same_duplicate(fields, invoice, customer_reference, receipt, receipt_by_id, problem["category"])
                                for problem in problems)
                if not duplicate:
                    blockers[invoice.id].append(f"Confira a linha rejeitada {row['line']} em {run.filename}.")
    return blockers, warnings, reviews


def evaluate_company(session: Session, company_id: UUID, reference_date: date) -> dict:
    base = select(Invoice, Customer.name, Customer.source_reference).join(Customer, and_(
        Customer.company_id == Invoice.company_id, Customer.id == Invoice.customer_id,
    )).where(
        Invoice.company_id == company_id, Invoice.direction == "receivable",
        Invoice.source_type == "import", Invoice.issued_on <= reference_date,
    )
    invoice_rows = session.execute(base.order_by(Invoice.id)).all()
    receipts = session.scalars(select(Receipt).join(Invoice, and_(
        Invoice.company_id == Receipt.company_id, Invoice.id == Receipt.invoice_id,
        Invoice.direction == Receipt.invoice_direction, Invoice.currency == Receipt.currency,
    )).where(
        Receipt.company_id == company_id, Invoice.source_type == "import", Invoice.issued_on <= reference_date,
        Receipt.received_on <= reference_date,
    ).order_by(Receipt.received_on, Receipt.id)).all()
    batches = {batch.id: batch for batch in session.execute(select(
        ImportBatch.id, ImportBatch.filename, ImportBatch.report["sheet"].as_string().label("sheet"),
    ).where(ImportBatch.company_id == company_id))}
    invoices_by_number = defaultdict(list)
    for invoice, customer, customer_reference in invoice_rows:
        invoices_by_number[invoice.number].append((invoice, customer, customer_reference))
    blockers, warnings, reviews = _quality(session, company_id, reference_date, invoices_by_number, receipts)

    for matches in invoices_by_number.values():
        if len(matches) > 1:
            for invoice, _, _ in matches:
                blockers[invoice.id].append("O número de documento é ambíguo nesta empresa.")

    invoices = [InvoiceInput(
        id=str(invoice.id), customer_id=str(invoice.customer_id), customer=customer, number=invoice.number,
        amount_cents=invoice.amount_cents, currency=invoice.currency, issued_on=invoice.issued_on,
        due_on=invoice.due_on, receivable_status=invoice.receivable_status, cancelled_on=invoice.cancelled_on,
        source=_origin(invoice, batches), issues=tuple(blockers[invoice.id]), warnings=tuple(warnings[invoice.id]),
    ) for invoice, customer, _ in invoice_rows]
    movements = [MovementInput(
        id=str(receipt.id), invoice_id=str(receipt.invoice_id), kind=receipt.movement_kind,
        reversal_of_id=str(receipt.reversal_of_id) if receipt.reversal_of_id else None, currency=receipt.currency,
        transaction_date=receipt.received_on, amount_cents=receipt.amount_cents, source=_origin(receipt, batches),
    ) for receipt in receipts]
    return analyze_receivables(reference_date, invoices, movements, reviews)


def history_entries(decisions):
    return [{
        "prior_status": decision.prior_status, "status": decision.status, "note": decision.note,
        "version": decision.version, "created_at": decision.created_at,
        "reference_date": decision.reference_date, "rules_version": decision.rules_version,
    } for decision in decisions]


def _with_workflow(candidate, company_id, stored, decisions, *, active, reference_date):
    identifier = stored.id if stored else uuid5(NAMESPACE_URL, f"nexora:receivables:{company_id}:{candidate['invoice_id']}")
    return {
        **candidate, "id": str(identifier), "persisted": stored is not None, "active": active,
        "status": stored.status if stored else "new", "version": stored.version if stored else 0,
        "history": history_entries(decisions),
        "snapshot_on": stored.snapshot_on if stored and not active else reference_date,
    }


def company_report(session: Session, company_id: UUID, reference_date: date, *, persist: bool = False) -> dict:
    report = evaluate_company(session, company_id, reference_date)
    stored = {str(item.invoice_id): item for item in session.scalars(select(ReceivableOpportunity).where(
        ReceivableOpportunity.company_id == company_id,
    ))}
    histories = defaultdict(list)
    for item in session.scalars(select(ReceivableDecision).where(
        ReceivableDecision.company_id == company_id,
    ).order_by(ReceivableDecision.version)):
        histories[item.opportunity_id].append(item)

    active = []
    current_ids = set()
    for candidate in report["opportunities"]:
        invoice_id = candidate["invoice_id"]
        current_ids.add(invoice_id)
        opportunity = stored.get(invoice_id)
        identifier = uuid5(NAMESPACE_URL, f"nexora:receivables:{company_id}:{invoice_id}")
        if persist and opportunity is None:
            opportunity = ReceivableOpportunity(
                id=identifier, company_id=company_id, invoice_id=UUID(invoice_id), currency=candidate["currency"],
                status="new", version=0, source_type="import", source_reference=f"detector:{invoice_id}",
                evaluated_on=reference_date, snapshot_on=reference_date, rules_version=report["rules_version"],
                snapshot=candidate, active=True,
            )
            session.add(opportunity)
        elif persist and reference_date >= opportunity.evaluated_on:
            opportunity.evaluated_on = opportunity.snapshot_on = reference_date
            opportunity.rules_version = report["rules_version"]
            opportunity.snapshot = candidate
            opportunity.active = True
        active.append(_with_workflow(candidate, company_id, opportunity, histories[identifier],
                                     active=True, reference_date=reference_date))

    inactive = []
    for invoice_id, opportunity in stored.items():
        if invoice_id not in current_ids and reference_date >= opportunity.evaluated_on:
            if persist:
                opportunity.active = False
                opportunity.evaluated_on = reference_date
            inactive.append(_with_workflow(opportunity.snapshot, company_id, opportunity, histories[opportunity.id],
                                           active=False, reference_date=reference_date))
    report["opportunities"] = active
    report["inactive_opportunities"] = sorted(inactive, key=lambda item: (item["document"], item["id"]))
    return report
