"""Local company-scoped quality reports and append-only review decisions."""

from collections import Counter
from collections.abc import Iterator
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, defer

from app.db.models import QualityDecision, QualityRun
from app.db.session import new_session
from app.quality_rules import summarize
from app.seed import DEMO_COMPANY_ID

router = APIRouter(prefix="/internal/quality")


def quality_session() -> Iterator[Session]:
    with new_session() as session:
        yield session


Db = Annotated[Session, Depends(quality_session)]


class DecisionInput(BaseModel):
    status: Literal["approved", "rejected", "deferred"]
    revision: int = Field(ge=0)
    note: str = Field(min_length=1, max_length=500, pattern=r"\S")


def decision_history(session, run_id):
    return list(session.scalars(select(QualityDecision).where(
        QualityDecision.run_id == run_id, QualityDecision.company_id == DEMO_COMPANY_ID,
    ).order_by(QualityDecision.revision, QualityDecision.created_at, QualityDecision.id)))


def scoped_run(session, run_id):
    run = session.scalar(select(QualityRun).options(defer(QualityRun.original_file)).where(
        QualityRun.id == run_id, QualityRun.company_id == DEMO_COMPANY_ID,
    ))
    if run is None:
        raise HTTPException(404, "Validação não encontrada.")
    return run


@router.get("")
def validations(session: Db):
    runs = session.scalars(select(QualityRun).options(defer(QualityRun.original_file)).where(
        QualityRun.company_id == DEMO_COMPANY_ID,
    ).order_by(QualityRun.created_at.desc(), QualityRun.id).limit(100))
    return [{"id": run.id, "filename": run.filename, "sheet": run.sheet, "created_at": run.created_at,
             **summarize(run.rows, run.problems)} for run in runs]


@router.get("/{run_id}")
def report(run_id: UUID, session: Db):
    run = scoped_run(session, run_id)
    history = decision_history(session, run_id)
    latest = {str(item.issue_id): item for item in history}
    problems = [{**problem, "status": latest[problem["id"]].status if problem["id"] in latest else "pending",
                 "revision": latest[problem["id"]].revision if problem["id"] in latest else 0}
                for problem in run.problems]
    return {"id": run.id, "filename": run.filename, "sheet": run.sheet, "header": run.header,
            "created_at": run.created_at, "rows": run.rows, "problems": problems,
            **summarize(run.rows, problems),
            "categories": dict(Counter(p["category"] for p in problems)),
            "pending": len({p["line"] for p in problems if p["status"] in {"pending", "deferred"}}),
            "audit": [{"issue_id": item.issue_id, "status": item.status, "prior_status": item.prior_status,
                       "note": item.note, "created_at": item.created_at, "revision": item.revision} for item in history]}


@router.post("/{run_id}/{issue_id}")
def review(run_id: UUID, issue_id: UUID, decision: DecisionInput, session: Db):
    run = scoped_run(session, run_id)
    if not any(problem["id"] == str(issue_id) for problem in run.problems):
        raise HTTPException(404, "Problema não encontrado.")
    previous = session.scalar(select(QualityDecision).where(
        QualityDecision.company_id == DEMO_COMPANY_ID, QualityDecision.run_id == run_id,
        QualityDecision.issue_id == issue_id,
    ).order_by(QualityDecision.revision.desc()).limit(1))
    revision = previous.revision if previous is not None else 0
    if revision != decision.revision:
        raise HTTPException(409, "A revisão mudou. Atualize a página e tente novamente.")
    session.add(QualityDecision(
        company_id=DEMO_COMPANY_ID, run_id=run_id, issue_id=issue_id, revision=revision + 1,
        status=decision.status, prior_status=previous.status if previous else "pending", note=decision.note.strip(),
        source_type="manual", source_reference=f"local-demo:{issue_id}:{revision + 1}",
    ))
    try:
        session.commit()
    except (IntegrityError, OperationalError) as error:
        raise HTTPException(409, "A revisão mudou ou o banco está ocupado. Atualize e tente novamente.") from error
    return {"status": decision.status, "revision": revision + 1}
