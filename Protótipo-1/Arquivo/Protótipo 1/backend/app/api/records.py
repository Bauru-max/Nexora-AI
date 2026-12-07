from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, PlainSerializer
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models
from app.db.session import get_session
from app.seed import DEMO_COMPANY_ID


router = APIRouter(prefix="/internal/companies", tags=["internal records"])
DbSession = Annotated[Session, Depends(get_session)]
SourceType = Literal["synthetic", "manual", "import"]
Direction = Literal["payable", "receivable"]
Cents = Annotated[int, PlainSerializer(str, return_type=str, when_used="json")]
Resource = Literal[
    "customers", "suppliers", "invoices", "payments", "receipts", "imports", "findings", "evidence"
]


class SourcedRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_type: SourceType
    source_reference: str
    created_at: datetime
    updated_at: datetime


class CompanyRecord(SourcedRecord):
    name: str


class DemoCompanyRecord(CompanyRecord):
    counts: dict[Resource, int]


class CompanyScopedRecord(SourcedRecord):
    company_id: UUID


class ImportedRecord(CompanyScopedRecord):
    import_id: UUID | None
    source_row: int | None


class CounterpartyRecord(ImportedRecord):
    name: str


class InvoiceRecord(ImportedRecord):
    number: str
    direction: Direction
    customer_id: UUID | None
    supplier_id: UUID | None
    amount_cents: Cents
    currency: str
    issued_on: date
    due_on: date


class SettlementRecord(ImportedRecord):
    invoice_id: UUID
    invoice_direction: Direction
    amount_cents: Cents
    currency: str


class PaymentRecord(SettlementRecord):
    paid_on: date


class ReceiptRecord(SettlementRecord):
    received_on: date
    movement_kind: Literal["receipt", "reversal", "credit_adjustment", "debit_adjustment"]
    reversal_of_id: UUID | None


class ImportRecord(CompanyScopedRecord):
    filename: str
    format: Literal["csv", "xlsx"]
    status: Literal["registered", "completed", "failed"]


class FindingRecord(ImportedRecord):
    title: str
    description: str
    status: str


class EvidenceRecord(ImportedRecord):
    finding_id: UUID
    description: str


class RecordPage(BaseModel):
    items: list[
        CounterpartyRecord
        | InvoiceRecord
        | PaymentRecord
        | ReceiptRecord
        | ImportRecord
        | FindingRecord
        | EvidenceRecord
    ]
    total: int
    limit: int
    offset: int


RECORD_TYPES = {
    "customers": (models.Customer, CounterpartyRecord),
    "suppliers": (models.Supplier, CounterpartyRecord),
    "invoices": (models.Invoice, InvoiceRecord),
    "payments": (models.Payment, PaymentRecord),
    "receipts": (models.Receipt, ReceiptRecord),
    "imports": (models.ImportBatch, ImportRecord),
    "findings": (models.Finding, FindingRecord),
    "evidence": (models.Evidence, EvidenceRecord),
}


def _get_company(session: Session, company_id: UUID) -> models.Company:
    company = session.get(models.Company, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    return company


@router.get("/demo", response_model=DemoCompanyRecord)
def get_demo_company(session: DbSession) -> DemoCompanyRecord:
    company = _get_company(session, DEMO_COMPANY_ID)
    counts = session.execute(
        select(
            *(
                select(func.count(model.id))
                .where(model.company_id == company.id)
                .scalar_subquery()
                .label(resource)
                for resource, (model, _schema) in RECORD_TYPES.items()
            )
        )
    ).mappings().one()
    return DemoCompanyRecord(
        **CompanyRecord.model_validate(company).model_dump(), counts=dict(counts)
    )


@router.get("/{company_id}", response_model=CompanyRecord)
def get_company(company_id: UUID, session: DbSession) -> CompanyRecord:
    return CompanyRecord.model_validate(_get_company(session, company_id))


@router.get("/{company_id}/{resource}", response_model=RecordPage)
def list_records(
    company_id: UUID,
    resource: Resource,
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=2_147_483_647)] = 0,
) -> RecordPage:
    _get_company(session, company_id)
    model, schema = RECORD_TYPES[resource]
    company_filter = model.company_id == company_id
    total = session.scalar(select(func.count(model.id)).where(company_filter))
    records = session.scalars(
        select(model)
        .where(company_filter)
        .order_by(model.created_at.desc(), model.id)
        .offset(offset)
        .limit(limit)
    )
    return RecordPage(
        items=[schema.model_validate(record) for record in records],
        total=total or 0,
        limit=limit,
        offset=offset,
    )
