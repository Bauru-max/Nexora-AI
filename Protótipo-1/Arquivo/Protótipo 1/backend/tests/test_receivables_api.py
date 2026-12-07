import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
from pathlib import Path
from uuid import UUID

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api import imports
from app.db import models
from app.db.session import create_database_engine, get_session
from app.main import app
from app.receivables import company_report
from app.seed import DEMO_COMPANY_ID, seed_demo


API = "/api/v1/internal/receivables"
IMPORTS = "/api/v1/internal/import-files"
DAY = "2026-12-07"
SAMPLES = Path(__file__).resolve().parents[2] / "data" / "synthetic"
SYNTHETIC = {"source_type": "synthetic", "source_reference": "test:seed"}


class LocalClient:
    def request(self, method, path, **options):
        async def send():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8000",
            ) as client:
                return await client.request(method, path, **options)

        return asyncio.run(send())

    def get(self, path, **options):
        return self.request("GET", path, **options)

    def post(self, path, **options):
        return self.request("POST", path, **options)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    engine = create_database_engine(URL.create("sqlite", database=str(tmp_path / "receivables.sqlite3")))
    models.Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        seed_demo(session)

    def sessions():
        with Session(engine) as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_session, sessions)
    monkeypatch.setattr(imports, "new_session", lambda: Session(engine))
    try:
        yield LocalClient(), engine
    finally:
        engine.dispose()


def import_file(client, filename, data):
    preview = client.post(f"{IMPORTS}/preview", params={"filename": filename}, content=data)
    assert preview.status_code == 200, preview.text
    body = preview.json()
    response = client.post(f"{IMPORTS}/confirm", params={
        "filename": filename, "fingerprint": body["fingerprint"],
        "mapping": json.dumps(body["mapping"]),
    }, content=data)
    assert response.status_code == 200, response.text
    return response.json()


def run(client, reference_date=DAY):
    response = client.post(f"{API}/run", params={"reference_date": reference_date}, json={})
    assert response.status_code == 200, response.text
    return response.json()


def test_financial_indicators_and_evidence_from_imported_fixtures(setup):
    client, engine = setup
    empty = client.get(API, params={"reference_date": DAY}).json()
    assert empty["currencies"] == []  # Preloaded synthetic ledger is outside the import cohort.
    for ext in ("csv", "xlsx"):
        filename = f"receivables-day5.{ext}"
        assert import_file(client, filename, (SAMPLES / filename).read_bytes())["accepted"] == 19

    response = client.get(API, params={"reference_date": DAY})
    assert response.status_code == 200
    report = response.json()
    assert report["rules_version"] == "receivables-v1"
    brl, usd = report["currencies"]
    assert brl["currency"] == "BRL" and usd["currency"] == "USD"
    assert {key: brl[key] for key in (
        "analyzed_cents", "received_cents", "eligible_principal_cents", "pending_cents", "overdue_cents",
        "future_cents", "due_today_cents", "overdue_count", "pending_customer_count", "delinquency_rate_percent",
        "average_days_overdue",
    )} == {
        "analyzed_cents": "3220000", "received_cents": "700000", "eligible_principal_cents": "2790000",
        "pending_cents": "2090000", "overdue_cents": "1690000", "future_cents": "280000", "due_today_cents": "120000",
        "overdue_count": 8, "pending_customer_count": 5, "delinquency_rate_percent": 60.57, "average_days_overdue": 54,
    }
    assert usd["overdue_cents"] == "500000" and usd["overdue_count"] == 2
    assert brl["ranking"][0]["pending_cents"] == "1400000"
    assert len(report["opportunities"]) == len(report["reviews"]) == 10
    reversed_invoice = next(row for row in report["opportunities"] if row["document"] == "XLSX5-REVERSE")
    reversal = next(row for row in reversed_invoice["evidence"] if row["kind"] == "reversal")
    assert reversal["filename"] == "receivables-day5.xlsx" and reversal["sheet"] == "records" and reversal["line"] == 15
    assert reversed_invoice["pending_cents"] == "50000" and reversal["reversal_of_id"]
    assert not reversed_invoice["persisted"] and reversed_invoice["status"] == "new"
    assert "original_file" not in response.text and '"original":' not in response.text
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(models.ReceivableOpportunity)) == 0


def test_reprocess_keeps_ids_decisions_and_financial_values(setup):
    client, engine = setup
    filename = "receivables-day5.csv"
    import_file(client, filename, (SAMPLES / filename).read_bytes())
    first = run(client)
    first_by_doc = {row["document"]: row for row in first["opportunities"]}
    opportunity = first_by_doc["CSV5-PARTIAL"]
    target = f"{API}/{opportunity['id']}/status"
    for version, status in enumerate(("in_analysis", "confirmed", "tracking", "discarded", "resolved", "new")):
        response = client.post(target, json={"status": status, "note": " Revisão sintética ", "expected_version": version})
        assert response.status_code == 200, response.text
        assert response.json()["history"][-1]["note"] == "Revisão sintética"
    response = client.post(target, json={"status": "resolved", "note": "Encerramento sem comprovante", "expected_version": 6})
    assert response.status_code == 200
    prior_count = len(response.json()["history"])
    assert client.post(target, json={"status": "resolved", "note": "Repetição", "expected_version": 7}).json()["version"] == 7
    assert client.post(target, json={"status": "new", "note": "Versão antiga", "expected_version": 6}).status_code == 409
    second = run(client)
    assert first["currencies"] == second["currencies"]
    revised = next(row for row in second["opportunities"] if row["id"] == opportunity["id"])
    assert revised["status"] == "resolved" and len(revised["history"]) == prior_count
    assert revised["pending_cents"] == opportunity["pending_cents"]
    assert revised["history"][-1]["reference_date"] == DAY
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(models.ReceivableOpportunity)) == 5
        history = session.scalars(select(models.ReceivableDecision).order_by(models.ReceivableDecision.version)).all()
        assert history[0].prior_status == "new" and history[-1].prior_status == "new"
        assert history[-1].snapshot["pending_cents"] == "200000"

    followup = (
        "record_type,reference,amount_cents,currency,transaction_date,invoice_reference\n"
        "receipt,TEST-NEW-EVIDENCE,200000,BRL,2026-12-08,CSV5-PARTIAL\n"
    ).encode()
    import_file(client, "new-evidence.csv", followup)
    later = run(client, "2026-12-08")
    inactive = next(row for row in later["inactive_opportunities"] if row["id"] == opportunity["id"])
    assert not inactive["active"] and inactive["status"] == "resolved"
    assert later["currencies"][0]["received_cents"] == "550000"
    historic = run(client)
    assert any(row["id"] == opportunity["id"] for row in historic["opportunities"])
    with Session(engine) as session:
        stored = session.scalar(select(models.ReceivableOpportunity).where(
            models.ReceivableOpportunity.invoice_id == models.Invoice.id, models.Invoice.number == "CSV5-PARTIAL",
        ))
        assert not stored.active and stored.evaluated_on == date(2026, 12, 8)


def test_concurrent_runs_and_status_changes_are_serialized(setup):
    client, engine = setup
    filename = "receivables-day5.csv"
    import_file(client, filename, (SAMPLES / filename).read_bytes())
    with ThreadPoolExecutor(max_workers=2) as workers:
        reports = list(workers.map(lambda _: run(client), range(2)))
    assert [row["id"] for row in reports[0]["opportunities"]] == [row["id"] for row in reports[1]["opportunities"]]
    target = f"{API}/{reports[0]['opportunities'][0]['id']}/status"
    with ThreadPoolExecutor(max_workers=2) as workers:
        responses = list(workers.map(lambda status: client.post(target, json={
            "status": status, "note": "Concorrência", "expected_version": 0,
        }), ("in_analysis", "discarded")))
    assert sorted(response.status_code for response in responses) == [200, 409]
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(models.ReceivableDecision)) == 1


def test_local_http_mutation_constraints(setup):
    client, _ = setup
    assert client.get(API, headers={"Host": "external.example:8000"}).status_code == 403
    assert client.get(API, params={"reference_date": "2026-02-30"}).status_code == 422
    assert client.get(API, params={"reference_date": "20261207"}).status_code == 422
    assert client.post(f"{API}/run", json={}, headers={"Origin": "https://external.example"}).status_code == 403
    assert client.post(f"{API}/run", json={}, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.post(f"{API}/run", data={"value": "invalid"}).status_code == 415
    assert client.post(f"{API}/run", content=b" " * 4097, headers={"Content-Type": "application/json"}).status_code == 413
    assert client.post(f"{API}/run", json={"company_id": str(DEMO_COMPANY_ID)}).status_code == 422
    assert client.post(f"{API}/{DEMO_COMPANY_ID}/status", json={
        "status": "resolved", "note": " ", "expected_version": 0,
    }).status_code == 422


def test_company_scope_for_report_status_and_database_keys(setup):
    client, engine = setup
    with Session(engine) as session, session.begin():
        second = models.Company(name="Segunda empresa", **SYNTHETIC)
        session.add(second)
        session.flush()
        customer = models.Customer(name="Cliente isolado", company_id=second.id, **SYNTHETIC)
        batch = models.ImportBatch(filename="tenant.csv", format="csv", status="completed", company_id=second.id, **SYNTHETIC)
        session.add_all((customer, batch))
        session.flush()
        invoice = models.Invoice(
            company_id=second.id, customer_id=customer.id, direction="receivable", number="TENANT-ONLY",
            issued_on=date(2026, 1, 1), due_on=date(2026, 9, 1), amount_cents=123456, currency="BRL",
            receivable_status="open", import_id=batch.id, source_row=2, source_type="import", source_reference="tenant:invoice",
        )
        session.add(invoice)
        session.flush()
        other = company_report(session, second.id, date.fromisoformat(DAY), persist=True)["opportunities"][0]
        with pytest.raises(IntegrityError), session.begin_nested():
            session.add(models.ReceivableDecision(
                company_id=DEMO_COMPANY_ID, opportunity_id=UUID(other["id"]), version=1, status="resolved", prior_status="new",
                note="Teste", reference_date=date.fromisoformat(DAY), rules_version="receivables-v1", snapshot={}, **SYNTHETIC,
            ))
            session.flush()
    assert client.get(API, params={"reference_date": DAY}).json()["opportunities"] == []
    assert client.post(f"{API}/{other['id']}/status", json={
        "status": "resolved", "note": "Tentativa entre empresas", "expected_version": 0,
    }).status_code == 404
