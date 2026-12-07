import asyncio
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
import httpx
import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.db import models
from app.db.session import create_database_engine, get_session
from app.main import app
from app.seed import DEMO_COMPANY_ID, DEMO_DATE, DEMO_IMPORT_ID, seed_demo


CONFIG_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"
EXPECTED_COUNTS = {
    "customers": 30, "suppliers": 20, "invoices": 100, "payments": 50,
    "receipts": 50, "imports": 1, "findings": 0, "evidence": 0,
}
SOURCE = {"source_type": "synthetic", "source_reference": "test:fixture"}
BIG_AMOUNT = 9_007_199_254_740_993


@pytest.fixture
def migrated_database(tmp_path, monkeypatch):
    url = URL.create("sqlite", database=str(tmp_path / "test.sqlite3"))
    monkeypatch.setenv("NEXORA_DATABASE_URL", url.render_as_string(hide_password=False))
    command.upgrade(Config(CONFIG_PATH), "head")
    yield url


@pytest.fixture
def engine(migrated_database):
    engine = create_database_engine(migrated_database)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def seeded_engine(engine):
    with Session(engine) as session, session.begin():
        assert seed_demo(session) == DEMO_COMPANY_ID
    return engine


def test_migration_roundtrip(engine):
    config = Config(CONFIG_PATH)
    tables = set(models.Base.metadata.tables)
    assert {"quality_runs", "quality_decisions"} <= tables
    assert tables <= set(inspect(engine).get_table_names())
    command.check(config)
    command.downgrade(config, "base")
    assert tables.isdisjoint(inspect(engine).get_table_names())
    command.upgrade(config, "head")
    assert tables <= set(inspect(engine).get_table_names())


def test_postgresql_migration_renders_without_connection(monkeypatch):
    monkeypatch.setenv("NEXORA_DATABASE_URL", "postgresql+psycopg://localhost/nexora")
    output = StringIO()
    command.upgrade(Config(CONFIG_PATH, output_buffer=output), "head", sql=True)
    ddl = output.getvalue()
    assert "id UUID" in ddl
    assert "amount_cents BIGINT" in ddl
    assert "TIMESTAMP WITH TIME ZONE" in ddl
    assert "FOREIGN KEY(company_id, invoice_id, invoice_direction, currency)" in ddl


def test_seed_is_reproducible_and_persists_after_reopening(migrated_database):
    first_engine = create_database_engine(migrated_database)
    with Session(first_engine) as session, session.begin():
        seed_demo(session)
    with Session(first_engine) as session:
        original = session.get(models.Company, DEMO_COMPANY_ID)
        assert original.name == "Nexora Demo Company"
        invoice_ids = set(session.scalars(select(models.Invoice.id)))
    first_engine.dispose()

    reopened = create_database_engine(migrated_database)
    try:
        with Session(reopened) as session, session.begin():
            seed_demo(session)
            assert set(session.scalars(select(models.Invoice.id))) == invoice_ids
            assert len(invoice_ids) == EXPECTED_COUNTS["invoices"]
            invoice = session.scalar(select(models.Invoice).where(models.Invoice.number == "DEMO-P-002"))
            payment = session.scalar(select(models.Payment).where(models.Payment.invoice_id == invoice.id))
            assert invoice.source_type == "synthetic"
            assert invoice.import_id == DEMO_IMPORT_ID and invoice.source_row > 0
            assert invoice.supplier.company_id == DEMO_COMPANY_ID
            assert payment.invoice.id == invoice.id
            assert 0 < payment.amount_cents < invoice.amount_cents
            assert invoice.created_at.tzinfo == UTC and invoice.created_at == invoice.updated_at
            assert session.get(models.ImportBatch, DEMO_IMPORT_ID).source_type == "synthetic"
    finally:
        reopened.dispose()


def test_seed_includes_labeled_source_rows_for_test_scenarios(seeded_engine):
    with Session(seeded_engine) as session:
        invoices = {i.number: i for i in session.scalars(select(models.Invoice))}
        for prefix, movement in (("P", models.Payment), ("R", models.Receipt)):
            duplicated = invoices[f"DEMO-{prefix}-001"]
            postings = list(session.scalars(select(movement).where(movement.invoice_id == duplicated.id)))
            assert len(postings) == 2 and postings[0].amount_cents == postings[1].amount_cents
            assert postings[0].id != postings[1].id and postings[0].source_row != postings[1].source_row

            diverging = invoices[f"DEMO-{prefix}-003"]
            posting = session.scalar(select(movement).where(movement.invoice_id == diverging.id))
            assert posting.amount_cents - diverging.amount_cents == 157

            overdue = invoices[f"DEMO-{prefix}-017"]
            assert overdue.due_on < DEMO_DATE
            assert session.scalar(select(movement.id).where(movement.invoice_id == overdue.id)) is None


def test_company_and_provenance_cannot_be_cross_linked(seeded_engine):
    with Session(seeded_engine) as session, session.begin():
        other_company = models.Company(name="Segunda Empresa de Teste", **SOURCE)
        session.add(other_company)
        session.flush()
        for values in ({"source_type": "import"}, {"import_id": DEMO_IMPORT_ID, "source_row": 2}):
            with pytest.raises(IntegrityError), session.begin_nested():
                session.add(models.Customer(
                    name="Cliente Fictício", company_id=other_company.id, **{**SOURCE, **values},
                ))
                session.flush()

        demo_customer = session.scalar(select(models.Customer.id).limit(1))
        with pytest.raises(IntegrityError), session.begin_nested():
            session.add(models.Invoice(
                company_id=other_company.id, customer_id=demo_customer, direction="receivable",
                number="TEST-FK", issued_on=DEMO_DATE, due_on=DEMO_DATE, amount_cents=123, **SOURCE,
            ))
            session.flush()


def test_payment_requires_a_matching_payable_invoice(seeded_engine):
    with Session(seeded_engine) as session:
        receivable = session.scalar(select(models.Invoice).where(models.Invoice.direction == "receivable"))
        session.add(models.Payment(
            company_id=DEMO_COMPANY_ID, invoice_id=receivable.id, paid_on=DEMO_DATE,
            amount_cents=123, currency="BRL", **SOURCE,
        ))
        with pytest.raises(IntegrityError):
            session.flush()


def test_evidence_foreign_key_and_relationship(seeded_engine):
    with Session(seeded_engine) as session, session.begin():
        finding = models.Finding(
            company_id=DEMO_COMPANY_ID, title="Fixture de integridade", description="Registro de teste",
            status="identified", **SOURCE,
        )
        session.add(finding)
        session.flush()
        session.add(models.Evidence(
            company_id=DEMO_COMPANY_ID, finding_id=finding.id, description="Evidência de teste", **SOURCE,
        ))
        session.flush()
        evidence = session.scalar(select(models.Evidence))
        assert evidence.finding.id == finding.id
        with pytest.raises(IntegrityError), session.begin_nested():
            session.add(models.Evidence(
                company_id=DEMO_COMPANY_ID, finding_id=uuid4(), description="Origem inexistente", **SOURCE,
            ))
            session.flush()


def test_money_is_exact_and_timestamp_updates(seeded_engine):
    with Session(seeded_engine) as session, session.begin():
        invoice = session.scalar(select(models.Invoice).where(models.Invoice.number == "DEMO-P-001"))
        initial = invoice.created_at
        invoice.amount_cents = BIG_AMOUNT
        invoice_id = invoice.id

    with Session(seeded_engine) as session:
        invoice = session.get(models.Invoice, invoice_id)
        assert type(invoice.amount_cents) is int and invoice.amount_cents == BIG_AMOUNT
        assert invoice.created_at == initial
        assert invoice.updated_at.tzinfo == UTC and invoice.updated_at != initial
        invoice.amount_cents = 19.95
        with pytest.raises(StatementError, match="integer cents"):
            session.flush()
        session.rollback()
        with pytest.raises(IntegrityError):
            session.execute(
                text("UPDATE invoices SET amount_cents = :amount WHERE id = :id"),
                {"amount": 19.95, "id": invoice_id.hex},
            )


def test_internal_queries_are_paginated_scoped_and_exact(seeded_engine, monkeypatch):
    with Session(seeded_engine) as session, session.begin():
        other = models.Company(name="Empresa Fictícia de Isolamento", **SOURCE)
        session.add(other)
        session.flush()
        other_id = other.id
        session.add(models.Customer(company_id=other_id, name="Cliente Teste Único", **SOURCE))
        seeded_invoice = session.scalar(select(models.Invoice).order_by(models.Invoice.id).limit(1))
        seeded_invoice.amount_cents = BIG_AMOUNT
        seeded_invoice.created_at = datetime(2026, 12, 7, 13, tzinfo=UTC)

    def override_session():
        with Session(seeded_engine) as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_session, override_session)

    async def request():
        base = "/api/v1/internal/companies"
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            demo = (await client.get(f"{base}/demo")).json()
            assert demo["counts"] == EXPECTED_COUNTS and demo["source_type"] == "synthetic"
            assert demo["id"] == str(DEMO_COMPANY_ID)

            first = await client.get(f"{base}/{DEMO_COMPANY_ID}/invoices?limit=1")
            assert first.status_code == 200
            one = first.json()
            assert one["total"] == 100 and one["items"][0]["amount_cents"] == str(BIG_AMOUNT)
            second = (await client.get(f"{base}/{DEMO_COMPANY_ID}/invoices?limit=1&offset=1")).json()
            assert one["items"][0]["id"] != second["items"][0]["id"]

            other_customers = (await client.get(f"{base}/{other_id}/customers")).json()
            assert other_customers["total"] == 1
            assert other_customers["items"][0]["company_id"] == str(other_id)
            other_invoices = (await client.get(f"{base}/{other_id}/invoices")).json()
            assert other_invoices["total"] == 0 and other_invoices["items"] == []
            assert (await client.get(f"{base}/{uuid4()}/invoices")).status_code == 404
            assert (await client.get(f"{base}/{DEMO_COMPANY_ID}/invoices?limit=101")).status_code == 422

    asyncio.run(request())
