"""Receivables analysis and manual workflow for the local demo company."""

from datetime import date, datetime
import os
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.db.models import ReceivableDecision, ReceivableOpportunity
from app.db.session import get_session, lock_company
from app.receivables import company_report, evaluate_company, history_entries
from app.seed import DEMO_COMPANY_ID


def require_local_host(request: Request):
    port = os.environ.get("NEXORA_BACKEND_PORT", "8000")
    hosts = request.headers.getlist("host")
    if len(hosts) != 1 or hosts[0] not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
        raise HTTPException(403, "A central está disponível no endereço local do backend.")


router = APIRouter(prefix="/internal/receivables", dependencies=[Depends(require_local_host)])
Db = Annotated[Session, Depends(get_session)]
ReferenceDate = Annotated[str | None, Query(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]
MAX_BODY_SIZE = 4096


class RunInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class StatusInput(RunInput):
    status: Literal["new", "in_analysis", "confirmed", "discarded", "tracking", "resolved"]
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    expected_version: Annotated[int, Field(ge=0, le=2**31 - 2)]


def _date(value):
    if value is None:
        return datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(422, "Informe uma data de referência válida.") from None


async def _mutation_body(request, model):
    port = os.environ.get("NEXORA_FRONTEND_PORT", "3001")
    local_origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
    origins = request.headers.getlist("origin")
    fetch_sites = request.headers.getlist("sec-fetch-site")
    if (origins and (len(origins) != 1 or origins[0] not in local_origins)) or fetch_sites not in ([], ["same-origin"]):
        raise HTTPException(403, "Origem da operação inválida.")
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(415, "Envie a operação em JSON.")
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > MAX_BODY_SIZE:
            raise HTTPException(413, "A operação excede o limite de tamanho.")
        payload.extend(chunk)
    try:
        return model.model_validate_json(payload)
    except ValidationError:
        raise HTTPException(422, "Confira os campos da operação e a justificativa.") from None


@router.get("")
def overview(session: Db, reference_date: ReferenceDate = None):
    try:
        if session.get_bind().dialect.name == "postgresql":
            session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        return company_report(session, DEMO_COMPANY_ID, _date(reference_date))
    except OperationalError as error:
        raise HTTPException(503, "Central de recebimentos indisponível. Tente novamente.") from error


def _lock_demo(session):
    if not lock_company(session, DEMO_COMPANY_ID):
        raise HTTPException(404, "A empresa de demonstração não está disponível.")


def _run(session, reference_date):
    try:
        with session.begin():
            _lock_demo(session)
            return company_report(session, DEMO_COMPANY_ID, reference_date, persist=True)
    except IntegrityError as error:
        raise HTTPException(409, "A análise encontrou dados em conflito. Atualize e tente novamente.") from error
    except OperationalError as error:
        raise HTTPException(503, "Banco indisponível ou ocupado. Tente novamente.") from error


@router.post("/run")
async def run(request: Request, session: Db, reference_date: ReferenceDate = None):
    await _mutation_body(request, RunInput)
    return await run_in_threadpool(_run, session, _date(reference_date))


def _change_status(session, opportunity_id, decision):
    try:
        with session.begin():
            _lock_demo(session)
            opportunity = session.scalar(select(ReceivableOpportunity).where(
                ReceivableOpportunity.company_id == DEMO_COMPANY_ID, ReceivableOpportunity.id == opportunity_id,
            ))
            if opportunity is None:
                raise HTTPException(404, "Oportunidade não encontrada.")
            if opportunity.version != decision.expected_version:
                raise HTTPException(409, "O status mudou. Atualize a central antes de tentar novamente.")
            if decision.status != opportunity.status:
                if decision.status == "confirmed":
                    report = evaluate_company(session, DEMO_COMPANY_ID, opportunity.evaluated_on)
                    candidate = next((row for row in report["opportunities"]
                                      if row["invoice_id"] == str(opportunity.invoice_id)), None)
                    if not opportunity.active or candidate != opportunity.snapshot:
                        raise HTTPException(409, "Salve uma análise atual com evidências válidas antes de confirmar.")
                version = opportunity.version + 1
                session.add(ReceivableDecision(
                    company_id=DEMO_COMPANY_ID, opportunity_id=opportunity.id, version=version,
                    note=decision.note, status=decision.status, prior_status=opportunity.status,
                    reference_date=opportunity.snapshot_on, rules_version=opportunity.rules_version,
                    snapshot=opportunity.snapshot, source_type="manual",
                    source_reference=f"local-demo:{opportunity.id}:{version}",
                ))
                opportunity.status = decision.status
                opportunity.version = version
                session.flush()
            history = session.scalars(select(ReceivableDecision).where(
                ReceivableDecision.company_id == DEMO_COMPANY_ID, ReceivableDecision.opportunity_id == opportunity_id,
            ).order_by(ReceivableDecision.version)).all()
            return {"status": opportunity.status, "version": opportunity.version, "history": history_entries(history)}
    except IntegrityError as error:
        raise HTTPException(409, "A oportunidade mudou. Atualize e tente novamente.") from error
    except OperationalError as error:
        raise HTTPException(503, "Banco indisponível ou ocupado. Tente novamente.") from error


@router.post("/{opportunity_id}/status")
async def change_status(opportunity_id: UUID, request: Request, session: Db):
    decision = await _mutation_body(request, StatusInput)
    return await run_in_threadpool(_change_status, session, opportunity_id, decision)
