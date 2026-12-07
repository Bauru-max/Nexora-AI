from dataclasses import replace
from datetime import date, timedelta

import pytest

from app.receivables_rules import (
    AGING_BUCKETS,
    RULES_VERSION,
    ClientBalance,
    InvoiceInput,
    MovementInput,
    Source,
    aging_bucket,
    analyze_receivables,
    financial_priority,
)


REFERENCE = date(2026, 12, 7)
ORIGIN = Source("receivables.csv", "CSV", 2, "import:receivable_invoice:demo")


def invoice(
    identifier, days=31, cents=10_000, currency="BRL", status="open", client="customer-1", **fields,
):
    values = {
        "id": identifier, "customer_id": client, "customer": client.title(), "number": f"N-{identifier}",
        "amount_cents": cents, "currency": currency, "issued_on": REFERENCE - timedelta(days=180),
        "due_on": REFERENCE - timedelta(days=days), "receivable_status": status, "cancelled_on": None,
        "source": ORIGIN,
    }
    return InvoiceInput(**(values | fields))


def movement(
    identifier, invoice_id, cents, kind="receipt", original=None, currency="BRL",
    booked_on=REFERENCE - timedelta(days=5),
):
    return MovementInput(
        identifier, invoice_id, kind, original, currency, booked_on, cents,
        Source("cash.xlsx", "records", 7, f"import:receipt:{identifier}"),
    )


@pytest.mark.parametrize(("days", "bucket"), [
    (-1, "future"), (0, "due_today"), (1, "overdue_1_7"), (7, "overdue_1_7"),
    (8, "overdue_8_15"), (15, "overdue_8_15"), (16, "overdue_16_30"), (30, "overdue_16_30"),
    (31, "overdue_31_60"), (60, "overdue_31_60"), (61, "overdue_61_90"), (90, "overdue_61_90"),
    (91, "overdue_91_plus"), (180, "overdue_91_plus"),
])
def test_aging_bucket_boundaries(days, bucket):
    assert aging_bucket(days) == bucket


def test_summary_uses_evaluable_principal_and_keeps_currencies_separate():
    portfolio = [
        invoice("paid"), invoice("partial", cents=20_000), invoice("old", days=91),
        invoice("future", days=-1, cents=5_000, client="customer-2"),
        invoice("today", days=0, cents=4_000, client="customer-2"),
        invoice("missing", cents=6_000, status="unknown"), invoice("over", cents=8_000),
        invoice("cancel", status="cancelled", cancelled_on=REFERENCE - timedelta(days=2)),
        invoice("USD", cents=18_000, currency="USD"),
    ]
    movements = [
        movement("paid-1", "paid", 10_000), movement("partial-1", "partial", 5_000),
        movement("credit", "partial", 2_000, "credit_adjustment"),
        movement("debit", "partial", 1_000, "debit_adjustment"),
        movement("over-1", "over", 9_000), movement("cancel-1", "cancel", 1_000),
        movement("orphan", "absent", 2_000),
    ]
    report = analyze_receivables(REFERENCE, portfolio, movements)
    assert report["rules_version"] == RULES_VERSION
    assert report["reference_date"] == "2026-12-07"
    brl, usd = report["currencies"]
    assert {key: value for key, value in brl.items() if key not in ("aging", "ranking")} == {
        "currency": "BRL", "analyzed_cents": "63000", "received_cents": "24000",
        "pending_cents": "33000", "overdue_cents": "24000", "future_cents": "5000",
        "due_today_cents": "4000", "eligible_principal_cents": "48000", "delinquency_rate_percent": 50.0,
        "overdue_count": 2, "pending_customer_count": 2, "average_days_overdue": 61.0,
    }
    assert [entry["bucket"] for entry in brl["aging"]] == list(AGING_BUCKETS)
    assert [entry["pending_cents"] for entry in brl["aging"]] == [
        "5000", "4000", "0", "0", "0", "14000", "0", "10000",
    ]
    assert brl["ranking"][0] == {
        "customer_id": "customer-1", "customer": "Customer-1", "pending_cents": "24000",
        "overdue_cents": "24000", "overdue_count": 2, "concentration_percent": 72.73,
    }
    assert (usd["currency"], usd["analyzed_cents"], usd["pending_cents"], usd["received_cents"]) == (
        "USD", "18000", "18000", "0",
    )
    assert {finding["invoice_id"] for finding in report["opportunities"]} == {"partial", "old", "USD"}
    assert {review["invoice_id"] for review in report["reviews"]} == {"missing", "over", "cancel", None}
    partial = next(item for item in report["opportunities"] if item["invoice_id"] == "partial")
    assert partial["confidence"] == "high"
    assert partial["original_cents"] == "20000"
    assert partial["pending_cents"] == "14000"
    assert any(record["filename"] == "cash.xlsx" and record["line"] == 7 for record in partial["evidence"])


def test_cash_is_net_of_explicit_reversals_and_partial_balance_as_of_date():
    invoiced = invoice("received", cents=10_000, status="unknown")
    paid = movement("receipt-1", invoiced.id, 10_000)
    first = movement("reverse-1", invoiced.id, 3_000, "reversal", paid.id, booked_on=REFERENCE)
    later = movement("reverse-2", invoiced.id, 7_000, "reversal", paid.id, booked_on=REFERENCE + timedelta(days=1))
    original_report = analyze_receivables(REFERENCE - timedelta(days=1), [invoiced], [later, paid, first])
    assert original_report["currencies"][0]["received_cents"] == "10000"
    assert original_report["opportunities"] == []

    report = analyze_receivables(REFERENCE, [invoiced], [later, paid, first])
    [item] = report["opportunities"]
    assert (item["received_cents"], item["pending_cents"], item["confidence"]) == ("7000", "3000", "medium")
    assert [(record["record_id"], record["reversal_of_id"]) for record in item["evidence"]] == [
        ("received", None), ("receipt-1", None), ("reverse-1", "receipt-1"),
    ]
    subsequent = analyze_receivables(REFERENCE + timedelta(days=1), [invoiced], [later, paid, first])
    [item] = subsequent["opportunities"]
    assert (item["received_cents"], item["pending_cents"], item["confidence"]) == ("0", "10000", "medium")


@pytest.mark.parametrize(
    ("bad_movement", "part_of_reason"),
    [
        (movement("excess", "i", 10_001, "reversal", "receipt"), "excedem o recebimento"),
        (movement("orphan", "i", 10, "reversal", "missing"), "sem recebimento original"),
        (movement("currency", "i", 10, currency="USD"), "moeda ou valor incompatível"),
        (movement("previous", "i", 10, booked_on=REFERENCE - timedelta(days=181)), "anterior à emissão"),
        (movement("duplicate", "i", 10, original="receipt"), "informado para outro tipo"),
        (movement("receipt", "i", 10), "Movimento repetido"),
    ],
)
def test_inconsistent_movements_block_classification(bad_movement, part_of_reason):
    report = analyze_receivables(
        REFERENCE, [invoice("i")], [movement("receipt", "i", 10_000), bad_movement],
    )
    assert report["opportunities"] == []
    assert report["currencies"][0]["received_cents"] == "0"
    assert report["currencies"][0]["delinquency_rate_percent"] is None
    assert part_of_reason in report["reviews"][0]["reason"]


def test_cancelled_invoice_leaves_indicators_on_effective_date():
    cancelled = invoice("i", status="cancelled", cancelled_on=REFERENCE)
    booked = movement("R", "i", 3_000)
    previous = analyze_receivables(REFERENCE - timedelta(days=1), [cancelled], [booked])
    assert previous["opportunities"][0]["pending_cents"] == "7000"
    effective = analyze_receivables(REFERENCE, [cancelled], [booked])
    assert effective["opportunities"] == effective["currencies"] == []
    assert "cancelada" in effective["reviews"][0]["reason"]
    assert effective["reviews"][0]["evidence"][-1]["kind"] == "cancellation"


def test_evidence_confidence_is_separate_and_missing_payment_is_not_treated_as_open():
    unsigned = invoice("unsigned", status="unknown")
    declared = invoice("declared")
    warning = replace(declared, id="warning", number="N-warning", warnings=("Data ambígua.",))
    blocked = replace(declared, id="blocked", number="N-blocked", issues=("Há registro incompatível.",))
    report = analyze_receivables(REFERENCE, [unsigned, declared, warning, blocked], [])
    assert {item["invoice_id"]: item["confidence"] for item in report["opportunities"]} == {
        "declared": "medium", "warning": "low",
    }
    assert len({item["priority"] for item in report["opportunities"]}) == 1
    assert {item["invoice_id"]: item["reason"] for item in report["reviews"]} == {
        "blocked": "Há registro incompatível.",
        "unsigned": "Evidência insuficiente sobre o saldo, confirme a situação do pagamento na origem.",
    }


@pytest.mark.parametrize(("days", "cents", "received", "count", "share", "priority"), [
    (15, 49_999, 0, 1, 100, "low"),
    (16, 50_000, 1, 1, 100, "medium"),
    (31, 250_000, 0, 2, 24, "high"),
    (91, 250_000, 0, 2, 24, "high"),
    (91, 250_000, 0, 2, 25, "critical"),
])
def test_priority_points_and_concentration_boundary(days, cents, received, count, share, priority):
    assert financial_priority(days, cents, received, ClientBalance("X", share, share, count), 100) == priority


def test_avoids_double_counting_ambiguous_invoices_and_keeps_large_integers_exact():
    value = 9_007_199_254_740_993
    portfolio = [
        invoice("first", cents=value), invoice("second", cents=value),
        invoice("dup-1", number="DUP"), invoice("dup-2", number="DUP"),
    ]
    report = analyze_receivables(REFERENCE, reversed(portfolio), [])
    assert report == analyze_receivables(REFERENCE, portfolio, [])
    assert len(report["reviews"]) == 2
    assert len(report["opportunities"]) == 2
    assert report["currencies"][0]["analyzed_cents"] == "18014398509481986"
    assert report["currencies"][0]["pending_cents"] == "18014398509481986"
    assert report["currencies"][0]["delinquency_rate_percent"] == 100.0


def test_zero_principal_after_documented_credit_and_unavailable_due_date():
    report = analyze_receivables(
        REFERENCE, [invoice("credit", status="unknown"), invoice("due", due_on=None)],
        [movement("discount", "credit", 10_000, "credit_adjustment")],
    )
    assert report["opportunities"] == []
    assert report["currencies"][0]["eligible_principal_cents"] == "0"
    assert report["currencies"][0]["average_days_overdue"] is None
    assert [item["invoice_id"] for item in report["reviews"]] == ["due"]
