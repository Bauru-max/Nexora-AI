"""Versioned, deterministic analysis of receivables in integer minor units."""

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date


RULES_VERSION = "receivables-v1"
AGING_LIMITS = (
    (7, "overdue_1_7"),
    (15, "overdue_8_15"),
    (30, "overdue_16_30"),
    (60, "overdue_31_60"),
    (90, "overdue_61_90"),
)
AGING_BUCKETS = (
    "future",
    "due_today",
    *(name for _, name in AGING_LIMITS),
    "overdue_91_plus",
)
PRIORITIES = ("critical", "high", "medium", "low")


@dataclass(frozen=True, slots=True)
class Source:
    filename: str | None
    sheet: str | None
    line: int | None
    reference: str


@dataclass(frozen=True, slots=True)
class InvoiceInput:
    id: str
    customer_id: str
    customer: str
    number: str
    amount_cents: int
    currency: str
    issued_on: date
    due_on: date | None
    receivable_status: str
    cancelled_on: date | None
    source: Source
    issues: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MovementInput:
    id: str
    invoice_id: str
    kind: str
    reversal_of_id: str | None
    currency: str
    transaction_date: date
    amount_cents: int
    source: Source


@dataclass(slots=True)
class Ledger:
    received: int = 0
    adjustments: int = 0
    has_receipt: bool = False
    issues: tuple[str, ...] = ()


@dataclass(slots=True)
class ClientBalance:
    name: str
    pending: int = 0
    overdue: int = 0
    overdue_count: int = 0


@dataclass(slots=True)
class CurrencyBalance:
    analyzed: int = 0
    received: int = 0
    eligible_principal: int = 0
    total_delay: int = 0
    bucket_amounts: Counter[str] = field(default_factory=Counter)
    bucket_counts: Counter[str] = field(default_factory=Counter)
    clients: dict[str, ClientBalance] = field(default_factory=dict)

    def register(self, invoice: InvoiceInput, principal: int, pending: int, days: int, bucket: str):
        self.eligible_principal += principal
        if not pending:
            return
        self.bucket_amounts[bucket] += pending
        self.bucket_counts[bucket] += 1
        client = self.clients.setdefault(invoice.customer_id, ClientBalance(invoice.customer))
        client.pending += pending
        if days > 0:
            self.total_delay += days
            client.overdue += pending
            client.overdue_count += 1

    def summary(self, currency: str) -> dict:
        pending = self.bucket_amounts.total()
        future = self.bucket_amounts["future"]
        due_today = self.bucket_amounts["due_today"]
        overdue = pending - future - due_today
        overdue_count = self.bucket_counts.total() - self.bucket_counts["future"] - self.bucket_counts["due_today"]
        ranking = sorted(self.clients.items(), key=lambda item: (-item[1].pending, item[1].name, item[0]))
        return {
            "currency": currency,
            "analyzed_cents": str(self.analyzed),
            "received_cents": str(self.received),
            "eligible_principal_cents": str(self.eligible_principal),
            "pending_cents": str(pending),
            "overdue_cents": str(overdue),
            "future_cents": str(future),
            "due_today_cents": str(due_today),
            "overdue_count": overdue_count,
            "pending_customer_count": len(ranking),
            "delinquency_rate_percent": rounded_fraction(100 * overdue, self.eligible_principal),
            "average_days_overdue": rounded_fraction(self.total_delay, overdue_count),
            "aging": [
                {"bucket": bucket, "pending_cents": str(self.bucket_amounts[bucket]), "invoice_count": self.bucket_counts[bucket]}
                for bucket in AGING_BUCKETS
            ],
            "ranking": [
                {"customer_id": customer_id, "customer": client.name, "pending_cents": str(client.pending),
                 "overdue_cents": str(client.overdue), "overdue_count": client.overdue_count,
                 "concentration_percent": rounded_fraction(100 * client.pending, pending)}
                for customer_id, client in ranking
            ],
        }


def rounded_fraction(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    hundredths = (200 * numerator + denominator) // (2 * denominator)
    return hundredths / 100


def aging_bucket(days: int) -> str:
    if days < 0:
        return "future"
    if days == 0:
        return "due_today"
    return next((name for upper, name in AGING_LIMITS if days <= upper), "overdue_91_plus")


def financial_priority(
    days: int, pending: int, received: int, client: ClientBalance, currency_pending: int,
) -> str:
    score = sum(days >= threshold for threshold in (16, 31, 61, 91))
    score += sum(pending >= threshold for threshold in (50_000, 250_000, 1_000_000))
    score += int(received > 0)
    if client.overdue_count > 1:
        score += 2 if client.pending * 4 >= currency_pending else 1
    if score >= 8:
        return "critical"
    if score >= 5:
        return "high"
    return "medium" if score >= 3 else "low"


def evidence(
    kind: str, record_id: str, source: Source, booked_on: date, currency: str,
    cents: int | None, reversal_of_id: str | None = None,
) -> dict:
    return {
        "kind": kind, "record_id": record_id, "transaction_date": booked_on.isoformat(),
        "amount_cents": str(cents) if cents is not None else None, "currency": currency,
        "filename": source.filename, "sheet": source.sheet, "line": source.line,
        "reference": source.reference, "reversal_of_id": reversal_of_id,
    }


def reconcile_movements(invoice: InvoiceInput, movements: list[MovementInput]) -> Ledger:
    originals = {movement.id: movement for movement in movements if movement.kind == "receipt"}
    reversals = Counter()
    issues = []
    adjustments = 0
    seen = set()
    for movement in movements:
        if movement.id in seen:
            issues.append("Movimento repetido na evidência financeira.")
            continue
        seen.add(movement.id)
        if movement.currency != invoice.currency or movement.amount_cents <= 0:
            issues.append("Movimento com moeda ou valor incompatível.")
        if movement.transaction_date < invoice.issued_on:
            issues.append("Movimento anterior à emissão da fatura.")
        if movement.kind == "reversal":
            original = originals.get(movement.reversal_of_id)
            if (
                original is None
                or original.currency != movement.currency
                or movement.transaction_date < original.transaction_date
            ):
                issues.append("Estorno sem recebimento original compatível.")
            else:
                reversals[original.id] += movement.amount_cents
        elif movement.reversal_of_id is not None:
            issues.append("Vínculo de estorno informado para outro tipo de movimento.")
        elif movement.kind == "credit_adjustment":
            adjustments -= movement.amount_cents
        elif movement.kind == "debit_adjustment":
            adjustments += movement.amount_cents
        elif movement.kind != "receipt":
            issues.append("Tipo de movimento financeiro desconhecido.")
    if any(total > originals[record_id].amount_cents for record_id, total in reversals.items()):
        issues.append("Estornos vinculados excedem o recebimento original.")
    if issues:
        return Ledger(issues=tuple(dict.fromkeys(issues)))
    received = sum(movement.amount_cents for movement in originals.values()) - reversals.total()
    return Ledger(received, adjustments, bool(originals))


def review_invoice(invoice: InvoiceInput, reasons: Iterable[str], records: list[dict]) -> dict:
    return {
        "invoice_id": invoice.id, "customer": invoice.customer, "document": invoice.number,
        "currency": invoice.currency, "reason": " ".join(dict.fromkeys(reasons)), "evidence": records,
    }


def opportunity(
    invoice: InvoiceInput, ledger: Ledger, pending: int, days: int, bucket: str, records: list[dict],
) -> dict:
    confidence = "high" if invoice.receivable_status == "open" and ledger.has_receipt else "medium"
    if invoice.warnings:
        confidence = "medium" if confidence == "high" else "low"
    recommendations = ["Verificar a situação do pagamento antes de entrar em contato com o cliente."]
    if ledger.received:
        reason = "Fatura vencida com recebimento parcial líquido documentado."
        recommendations.append("Conferir comprovantes e revisar o saldo do pagamento parcial.")
    elif ledger.has_receipt:
        reason = "Fatura vencida com recebimentos integralmente estornados."
        recommendations.append("Conferir o recebimento e os comprovantes de estorno.")
    else:
        reason = "Fatura declarada em aberto na origem, com vencimento anterior à data de referência."
    if ledger.adjustments:
        reason += " O saldo inclui ajustes identificados."
        recommendations.append("Conferir os documentos dos ajustes vinculados à fatura.")
    if days > 90:
        recommendations.append("Priorizar o recebimento antigo e avaliar uma negociação após confirmar o saldo.")
    if invoice.warnings:
        reason += " " + " ".join(dict.fromkeys(invoice.warnings))
        recommendations.append("Verificar as ocorrências de qualidade antes de confirmar a oportunidade.")
    return {
        "invoice_id": invoice.id, "customer_id": invoice.customer_id, "customer": invoice.customer,
        "document": invoice.number, "original_cents": str(invoice.amount_cents), "currency": invoice.currency,
        "received_cents": str(ledger.received), "pending_cents": str(pending),
        "issued_on": invoice.issued_on.isoformat(), "due_on": invoice.due_on.isoformat(),
        "days_overdue": days, "bucket": bucket, "confidence": confidence, "reason": reason,
        "recommendations": recommendations, "evidence": records,
    }


def analyze_receivables(
    reference_date: date,
    invoices: Iterable[InvoiceInput],
    movements: Iterable[MovementInput],
    reviews: Iterable[dict] = (),
) -> dict:
    portfolio = sorted(
        (invoice for invoice in invoices if invoice.issued_on <= reference_date),
        key=lambda invoice: (invoice.currency, invoice.number, invoice.id),
    )
    documents = Counter(invoice.number for invoice in portfolio)
    by_invoice = defaultdict(list)
    for movement in movements:
        if movement.transaction_date <= reference_date:
            by_invoice[movement.invoice_id].append(movement)

    currencies = defaultdict(CurrencyBalance)
    opportunities = []
    review_rows = list(reviews)
    for invoice in portfolio:
        booked = sorted(by_invoice.pop(invoice.id, ()), key=lambda movement: (movement.transaction_date, movement.id))
        records = [evidence("invoice", invoice.id, invoice.source, invoice.issued_on, invoice.currency, invoice.amount_cents)]
        records.extend(
            evidence(movement.kind, movement.id, movement.source, movement.transaction_date,
                     movement.currency, movement.amount_cents, movement.reversal_of_id)
            for movement in booked
        )
        ledger = reconcile_movements(invoice, booked)
        is_cancelled = invoice.cancelled_on is not None and invoice.cancelled_on <= reference_date
        issues = list(invoice.issues) + list(ledger.issues)
        if documents[invoice.number] > 1:
            review_rows.append(review_invoice(invoice, [*issues, "Documento de fatura ambíguo ou duplicado."], records))
            continue
        if invoice.amount_cents <= 0:
            issues.append("Valor original da fatura não positivo.")
        if not invoice.customer_id or not invoice.customer or not invoice.number:
            issues.append("Cliente ou documento financeiro insuficiente.")
        if invoice.due_on is None or invoice.due_on < invoice.issued_on:
            issues.append("Vencimento ausente ou anterior à emissão.")
        if invoice.receivable_status == "cancelled" and invoice.cancelled_on is None:
            issues.append("Cancelamento sem data registrada.")
        if invoice.cancelled_on is not None and (
            invoice.cancelled_on < invoice.issued_on or invoice.receivable_status != "cancelled"
        ):
            issues.append("Cancelamento inconsistente com a data de emissão ou situação da fatura.")
        if is_cancelled:
            records.append(evidence("cancellation", invoice.id, invoice.source, invoice.cancelled_on, invoice.currency, None))
            if ledger.received > 0:
                issues.append("Fatura cancelada com recebimento líquido ainda vinculado.")
            if any(movement.transaction_date > invoice.cancelled_on for movement in booked):
                issues.append("Fatura com movimento posterior ao cancelamento.")
            if issues:
                review_rows.append(review_invoice(invoice, issues, records))
            continue

        totals = currencies[invoice.currency]
        if invoice.amount_cents > 0:
            totals.analyzed += invoice.amount_cents
        if not invoice.issues and not ledger.issues:
            totals.received += ledger.received
        principal = invoice.amount_cents + ledger.adjustments
        if principal < 0:
            issues.append("Ajustes credores excedem o valor faturado e os ajustes devedores.")
        elif ledger.received > principal:
            issues.append("Recebimentos líquidos excedem o valor faturado após os ajustes.")
        pending = principal - ledger.received
        if pending > 0 and not ledger.has_receipt and invoice.receivable_status != "open":
            issues.append("Evidência insuficiente sobre o saldo, confirme a situação do pagamento na origem.")
        if issues:
            review_rows.append(review_invoice(invoice, issues, records))
            continue

        days = (reference_date - invoice.due_on).days
        bucket = aging_bucket(days)
        totals.register(invoice, principal, pending, days, bucket)
        if days > 0 and pending > 0:
            opportunities.append(opportunity(invoice, ledger, pending, days, bucket, records))

    orphaned = sorted(
        (movement for entries in by_invoice.values() for movement in entries),
        key=lambda movement: (movement.transaction_date, movement.id),
    )
    for movement in orphaned:
        review_rows.append({
            "invoice_id": None, "customer": None, "document": None, "currency": movement.currency,
            "reason": "Movimento sem fatura disponível na data de referência.",
            "evidence": [evidence(movement.kind, movement.id, movement.source, movement.transaction_date,
                                  movement.currency, movement.amount_cents, movement.reversal_of_id)],
        })
    for item in opportunities:
        totals = currencies[item["currency"]]
        client = totals.clients[item["customer_id"]]
        currency_pending = totals.bucket_amounts.total()
        item["priority"] = financial_priority(
            item["days_overdue"], int(item["pending_cents"]), int(item["received_cents"]),
            client, currency_pending,
        )
        item["priority_basis"] = {
            "customer_overdue_count": client.overdue_count,
            "customer_pending_cents": str(client.pending),
            "currency_pending_cents": str(currency_pending),
            "customer_concentration_percent": rounded_fraction(100 * client.pending, currency_pending),
        }
    opportunities.sort(key=lambda item: (
        PRIORITIES.index(item["priority"]), item["currency"], -int(item["pending_cents"]),
        -item["days_overdue"], item["document"], item["invoice_id"],
    ))
    return {
        "reference_date": reference_date.isoformat(), "rules_version": RULES_VERSION,
        "currencies": [totals.summary(currency) for currency, totals in sorted(currencies.items())],
        "opportunities": opportunities, "reviews": review_rows,
    }
