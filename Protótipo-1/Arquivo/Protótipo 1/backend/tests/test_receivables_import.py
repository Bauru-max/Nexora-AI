import csv
from io import StringIO
from pathlib import Path

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import select
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from app.db.models import Company, Customer, Invoice, QualityRun, Receipt
from app.db.session import create_database_engine
from app.import_files import FIELDS, prepare
from app.seed import DEMO_COMPANY_ID


ROOT = Path(__file__).resolve().parents[2]
CUSTOMER = "seed:nexora-demo:v1:customer:21"


@pytest.fixture
def engine(tmp_path, monkeypatch):
    url = URL.create("sqlite", database=str(tmp_path / "receivables-import.sqlite3"))
    monkeypatch.setenv("NEXORA_DATABASE_URL", url.render_as_string())
    command.upgrade(Config(ROOT / "backend/alembic.ini"), "head")
    engine = create_database_engine(url)
    with Session(engine) as session, session.begin():
        session.add(Company(id=DEMO_COMPANY_ID, name="Nexora Demo", source_type="synthetic", source_reference="test-company"))
        session.flush()
        session.add_all([
            Customer(company_id=DEMO_COMPANY_ID, name=f"Cliente {index}", source_type="synthetic",
                     source_reference=f"seed:nexora-demo:v1:customer:{index}")
            for index in range(21, 30)
        ])
    yield engine
    engine.dispose()


def invoice(reference, currency="BRL", **fields):
    return {
        "record_type": "receivable_invoice", "reference": reference, "amount_cents": 20000,
        "currency": currency, "transaction_date": "2026-11-01", "due_date": "2026-12-01",
        "counterparty_reference": CUSTOMER, **fields,
    }


def movement(reference, invoice_reference, **fields):
    return {
        "record_type": "receipt", "reference": reference, "amount_cents": 10000,
        "currency": "BRL", "transaction_date": "2026-11-20", "invoice_reference": invoice_reference,
        **fields,
    }


def encode_csv(rows, amount_field="amount_cents"):
    output = StringIO()
    fields = [field for field in FIELDS if field != "amount_brl" and field != "category"]
    fields[fields.index("amount_cents")] = amount_field
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def preview_and_confirm(engine, name, content):
    with Session(engine) as session:
        preview = prepare(session, name, content, None, False)
    with Session(engine) as session:
        confirmed = prepare(session, name, content, preview["mapping"], True)
    assert confirmed["rows"] == preview["rows"]
    return confirmed


def test_import_both_receivables_fixtures_with_provenance(engine):
    for extension, prefix in (("csv", "CSV5"), ("xlsx", "XLSX5")):
        name = f"receivables-day5.{extension}"
        content = (ROOT / "data/synthetic" / name).read_bytes()
        report = preview_and_confirm(engine, name, content)
        assert (report["accepted"], report["rejected"]) == (19, 3)
        assert [row["line"] for row in report["rows"] if "error" in row] == [21, 22, 23]
        with Session(engine) as session:
            receipts = session.scalars(select(Receipt).where(Receipt.source_reference.like(f"import:receipt:{prefix}-%"))).all()
            assert len(receipts) == 8
            reversal = next(row for row in receipts if row.movement_kind == "reversal")
            original = session.get(Receipt, reversal.reversal_of_id)
            assert (reversal.source_row, reversal.amount_cents, original.source_row, original.amount_cents) == (15, 50000, 16, 180000)
            assert str(reversal.import_id) == report["id"]
            paid = session.scalar(select(Invoice).where(Invoice.number == f"{prefix}-PAID"))
            assert paid.receivable_status == "unknown"
            usd = session.scalar(select(Invoice).where(Invoice.number == f"{prefix}-USD"))
            assert (usd.currency, usd.amount_cents, usd.receivable_status) == ("USD", 250000, "open")
            run = session.scalar(select(QualityRun).where(QualityRun.filename == name))
            assert run.original_file == content
            rows = {row["line"]: row for row in run.rows}
            assert rows[15]["normalized"]["reversal_of"] == f"{prefix}-R-REVERSE"
            assert rows[22]["normalized"]["invoice_reference"] == f"{prefix}-UNMATCHED"
            assert not rows[22]["accepted"]


def test_amount_brl_rejects_other_currencies(engine):
    rows = [invoice("BRL-001"), invoice("USD-001", "USD")]
    for row in rows:
        row["amount_brl"] = "200,00"
        del row["amount_cents"]
    report = preview_and_confirm(engine, "reais.csv", encode_csv(rows, amount_field="amount_brl"))
    assert (report["accepted"], report["rejected"]) == (1, 1)
    assert "exclusiva da moeda BRL" in report["rows"][1]["error"]
    with Session(engine) as session:
        assert session.scalars(select(Invoice.number)).all() == ["BRL-001"]
        run = session.scalar(select(QualityRun))
        assert any(issue["line"] == 3 and issue["category"] == "moeda" for issue in run.problems)


def test_cancelled_invoice_requires_valid_cancellation_date(engine):
    rows = [
        invoice("CANCEL-VALID", invoice_status="cancelada", cancelled_on="2026-11-01"),
        invoice("CANCEL-MISSING", invoice_status="cancelled"),
        invoice("CANCEL-EARLY", invoice_status="cancelled", cancelled_on="2026-10-31"),
        invoice("CANCEL-OPEN", invoice_status="open", cancelled_on="2026-11-10"),
    ]
    report = preview_and_confirm(engine, "cancelamentos.csv", encode_csv(rows))
    assert (report["accepted"], report["rejected"]) == (1, 3)
    assert all("cancelamento" in row["error"] for row in report["rows"][1:])
    with Session(engine) as session:
        saved = session.scalar(select(Invoice))
        assert (saved.number, saved.receivable_status, saved.cancelled_on) == ("CANCEL-VALID", "cancelled", saved.issued_on)


def test_adjustments_use_positive_amount_and_explicit_kind(engine):
    rows = [
        invoice("ADJUST-INV", "EUR"),
        movement("CREDIT", "ADJUST-INV", currency="EUR", amount_cents=1200, movement_kind="ajuste a crédito"),
        movement("DEBIT", "ADJUST-INV", currency="EUR", amount_cents=450, movement_kind="debit_adjustment"),
        movement("NEGATIVE", "ADJUST-INV", currency="EUR", amount_cents=-450, movement_kind="debit_adjustment"),
    ]
    report = preview_and_confirm(engine, "ajustes.csv", encode_csv(rows))
    assert (report["accepted"], report["rejected"]) == (3, 1)
    with Session(engine) as session:
        saved = {row.movement_kind: (row.amount_cents, row.currency, row.reversal_of_id) for row in session.scalars(select(Receipt))}
        assert saved == {"credit_adjustment": (1200, "EUR", None), "debit_adjustment": (450, "EUR", None)}


def test_reversal_validates_link_date_and_accumulated_amount_across_batches(engine):
    first_batch = [invoice("BRL-A"), invoice("BRL-B"), invoice("USD-A", "USD"), movement("ORIGINAL", "BRL-A")]
    assert preview_and_confirm(engine, "originais.csv", encode_csv(first_batch))["accepted"] == 4
    reversal = {"movement_kind": "reversal", "reversal_of": "ORIGINAL", "transaction_date": "2026-11-21"}
    applied = [movement("REVERSAL-A", "BRL-A", amount_cents=5000, **reversal)]
    assert preview_and_confirm(engine, "estorno-parcial.csv", encode_csv(applied))["accepted"] == 1
    invalid = [
        movement("REVERSAL-WRONG-INVOICE", "BRL-B", amount_cents=1, **reversal),
        movement("REVERSAL-WRONG-CURRENCY", "USD-A", amount_cents=1, currency="USD", **reversal),
        movement("REVERSAL-EARLY", "BRL-A", amount_cents=1, **{**reversal, "transaction_date": "2026-11-19"}),
        movement("REVERSAL-EXCESS", "BRL-A", amount_cents=5001, **reversal),
        movement("REVERSAL-B", "BRL-A", amount_cents=5000, **reversal),
    ]
    report = preview_and_confirm(engine, "estornos.csv", encode_csv(invalid))
    assert (report["accepted"], report["rejected"]) == (1, 4)
    errors = [row["error"] for row in report["rows"] if "error" in row]
    assert [error for error in errors if "incompatível" in error] == errors[:2]
    assert "igual ou posterior" in errors[2]
    assert "excedem" in errors[3]
    with Session(engine) as session:
        receipts = session.scalars(select(Receipt)).all()
        original = next(row for row in receipts if row.movement_kind == "receipt")
        assert len(receipts) == 3
        assert [row.reversal_of_id for row in receipts if row.movement_kind == "reversal"] == [original.id, original.id]
