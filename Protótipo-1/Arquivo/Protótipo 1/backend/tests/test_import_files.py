import asyncio
import json
from pathlib import Path
from io import BytesIO

from alembic import command
from alembic.config import Config
import httpx
from openpyxl import Workbook
import pytest
from sqlalchemy import select
from sqlalchemy.engine import URL

from app.api import imports
from app.db.models import Invoice, Payment
from app.db.session import create_database_engine
from app.import_files import MAX_BYTES, read_table
from app.main import app
from app.seed import seed_demo
from sqlalchemy.orm import Session


ROOT = Path(__file__).resolve().parents[2]
PATH = "/api/v1/internal/import-files"
MAPPING = dict(zip(
    ("record_type", "reference", "amount_brl", "currency", "transaction_date",
     "due_date", "counterparty_reference", "invoice_reference"), range(8), strict=True,
))


def request(method, url, **kwargs):
    async def send():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            return await client.request(method, url, **kwargs)
    return asyncio.run(send())


@pytest.fixture
def database(tmp_path, monkeypatch):
    url = URL.create("sqlite", database=str(tmp_path / "imports.sqlite3"))
    monkeypatch.setenv("NEXORA_DATABASE_URL", url.render_as_string())
    command.upgrade(Config(ROOT / "backend/alembic.ini"), "head")
    engine = create_database_engine(url)
    monkeypatch.setattr(imports, "new_session", lambda: Session(engine))
    with Session(engine) as session, session.begin():
        seed_demo(session)
    yield engine
    engine.dispose()


@pytest.mark.parametrize("format", ["csv", "xlsx"])
def test_upload_preview_confirm_history_and_duplicate(database, format):
    filename = f"importacao-demo.{format}"
    content = (ROOT / "data/synthetic" / filename).read_bytes()
    params = {"filename": filename, "mapping": json.dumps(MAPPING)}
    response = request("POST", PATH + "/preview", params=params, content=content)
    assert response.status_code == 200, response.text
    preview = response.json()
    assert (preview["accepted"], preview["rejected"]) == (2, 1)
    assert preview["rows"][-1]["line"] == 4
    with Session(database) as session:
        assert session.scalar(select(Invoice.id).where(Invoice.source_type == "import")) is None
    assert request("POST", PATH + "/confirm", params=params, content=content).status_code == 409
    params["fingerprint"] = preview["fingerprint"]
    assert request("POST", PATH + "/confirm", params=params, content=content + b"x").status_code == 409
    result = request("POST", PATH + "/confirm", params=params, content=content)
    assert result.status_code == 200, result.text
    assert result.json()["id"]
    history = request("GET", PATH).json()
    batch = next(batch for batch in history if batch["id"] == result.json()["id"])
    assert batch["report"]["rejected"] == 1
    assert request("POST", PATH + "/preview", params={**params, "filename": "renomeado." + format},
                       content=content).status_code == 409
    with Session(database) as session:
        invoice = session.scalar(select(Invoice).where(Invoice.source_type == "import"))
        assert invoice.amount_cents == (123456 if format == "csv" else 320519)
        assert invoice.source_row == 2 and str(invoice.import_id) == batch["id"]
        if format == "csv":
            assert session.scalar(select(Payment).where(Payment.invoice_id == invoice.id)).amount_cents == 20001


def test_xlsx_formula_is_identified():
    book = Workbook()
    book.active.append(["Valor"])
    book.active.append(["=2+2"])
    stream = BytesIO()
    book.save(stream)
    assert read_table("formula.xlsx", stream.getvalue())[1][1][2] is True


def test_formats_and_size(database):
    for filename, data, status in (
        ("x.xlsm", b"macro", 422), ("falso.xlsx", b"invalid", 422),
        ("utf.csv", b"\xff", 422), ("big.csv", b"x" * (MAX_BYTES + 1), 413),
    ):
        assert request("POST", PATH + "/preview", params={"filename": filename}, content=data).status_code == status
