import asyncio
from datetime import date
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api import imports, quality
from app.db.models import Company, Invoice, QualityDecision, QualityRun
from app.db.session import create_database_engine
from app.main import app
from app.quality_rules import parse_amount, parse_date, summarize
from app.seed import seed_demo

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("text, expected", [("R$ 1.234,56", 123456), ("1,234.56", 123456),
                                             ("-10,02", -1002), ("10.25", 1025)])
def test_currency_formats(text, expected):
    assert parse_amount(text, True) == expected


@pytest.mark.parametrize("value", ["1.234", "1,234", "nan", "10,2589"])
def test_ambiguous_or_invalid_amount(value):
    with pytest.raises(ValueError):
        parse_amount(value, True)


def test_dates_and_index():
    assert parse_date("12/31/2026") == date(2026, 12, 31)
    assert parse_date("03/05/2026") == date(2026, 5, 3)
    assert parse_date("2027-01-01") == date(2027, 1, 1)
    with pytest.raises(ValueError):
        parse_date("31/02/2026")
    result = summarize([{}, {}, {}], [
        {"line": 2, "severity": "high", "category": "duplicidade"},
        {"line": 2, "severity": "low", "category": "formatação"},
        {"line": 3, "severity": "critical", "category": "valor"},
    ])
    assert (result["score"], result["valid"], result["duplicates"]) == (53, 1, 1)


@pytest.fixture
def engine(tmp_path, monkeypatch):
    url = URL.create("sqlite", database=str(tmp_path / "quality.sqlite3"))
    monkeypatch.setenv("NEXORA_DATABASE_URL", url.render_as_string())
    command.upgrade(Config(ROOT / "backend/alembic.ini"), "head")
    engine = create_database_engine(url)
    for module in (imports, quality):
        monkeypatch.setattr(module, "new_session", lambda: Session(engine))
    with Session(engine) as session, session.begin():
        seed_demo(session)
    yield engine
    engine.dispose()


def test_import_quality_review_audit_and_isolation(engine):
    async def run():
        base = "/api/v1/internal"
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            for ext in ("csv", "xlsx"):
                name = "qualidade-demo." + ext
                data = (ROOT / "data/synthetic" / name).read_bytes()
                params = {"filename": name}
                preview = await client.post(base + "/import-files/preview", params=params, content=data)
                assert preview.status_code == 200, preview.text
                assert preview.json()["ready"]
                import json

                params.update(mapping=json.dumps(preview.json()["mapping"]), fingerprint="sha256:" + sha256(data).hexdigest())
                response = await client.post(base + "/import-files/confirm", params=params, content=data)
                assert response.status_code == 200 and response.json()["id"], response.text
                assert (await client.post(base + "/import-files/confirm", params=params, content=data)).status_code == 409
            runs = (await client.get(base + "/quality")).json()
            assert len(runs) == 2
            reports = [(await client.get(base + "/quality/" + run["id"])).json() for run in runs]
            assert {item["duplicates"] for item in reports} == {0, 1}
            report = reports[0]
            assert report["total"] == 8
            assert {"data", "ambiguidade", "categoria", "moeda", "documento", "vencimento", "vínculo"} <= set(report["categories"])
            issue = next(p for p in report["problems"] if p["category"] == "ambiguidade")
            endpoint = f'{base}/quality/{report["id"]}/{issue["id"]}'
            for revision, status in enumerate(("approved", "rejected", "deferred")):
                result = await client.post(endpoint, json={"revision": revision, "status": status, "note": "Revisão fictícia"})
                assert result.status_code == 200
            assert (await client.post(endpoint, json={"revision": 0, "status": "approved", "note": "Antiga"})).status_code == 409
            updated = (await client.get(base + "/quality/" + report["id"])).json()
            assert [(event["prior_status"], event["status"]) for event in updated["audit"]] == [
                ("pending", "approved"), ("approved", "rejected"), ("rejected", "deferred"),
            ]
            with Session(engine) as session, session.begin():
                saved = session.scalars(select(QualityRun)).all()
                assert len(saved) == 2
                assert all(record.original_file == (ROOT / "data/synthetic" / record.filename).read_bytes() for record in saved)
                assert session.scalar(select(Invoice.amount_cents).where(Invoice.number == "D4-REF-COMUM")) == 123456
                company = Company(name="Outra empresa fictícia", source_type="synthetic", source_reference="quality-test")
                session.add(company)
                session.flush()
                outsider = QualityRun(company_id=company.id, filename="privado.csv", sheet="CSV", original_file=b"x",
                                      header=[], rows=[], problems=[], source_reference="quality-test", source_type="synthetic")
                session.add(outsider)
                session.flush()
                outsider_id = outsider.id
                with pytest.raises(IntegrityError), session.begin_nested():
                    session.add(QualityDecision(company_id=company.id, run_id=saved[0].id, issue_id=uuid4(),
                                                revision=1, prior_status="pending", status="approved", note="teste",
                                                source_type="manual", source_reference="quality-test"))
                    session.flush()
            assert (await client.get(f"{base}/quality/{outsider_id}")).status_code == 404
            assert (await client.post(f"{base}/quality/{outsider_id}/{issue['id']}",
                                      json={"revision": 0, "status": "approved", "note": "teste"})).status_code == 404

    asyncio.run(run())
