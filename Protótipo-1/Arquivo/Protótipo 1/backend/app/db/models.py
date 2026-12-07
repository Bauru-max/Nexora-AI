"""Discovery records and tenant-scoped database constraints."""

from datetime import date, datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    LargeBinary,
    JSON,
    Index,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    })


class UTCTimestamp(TypeDecorator[datetime]):
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.utcoffset() is None:
            raise ValueError("Timestamps require a time zone")
        utc = value.astimezone(timezone.utc)
        return utc.replace(tzinfo=None) if dialect.name == "sqlite" else utc

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class CentAmount(TypeDecorator[int]):
    impl = BigInteger
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None and type(value) is not int:
            raise ValueError("Monetary amounts must be integer cents")
        return value


class Record:
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(UTCTimestamp(), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UTCTimestamp(), server_default=func.now(), onupdate=func.now()
    )
    source_type: Mapped[str] = mapped_column(String(16))
    source_reference: Mapped[str] = mapped_column(String(255))


class TenantRecord(Record):
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)


class TraceableRecord(TenantRecord):
    import_id: Mapped[UUID | None] = mapped_column(Uuid)
    source_row: Mapped[int | None]


class MonetaryRecord(TraceableRecord):
    amount_cents: Mapped[int] = mapped_column(CentAmount())
    currency: Mapped[str] = mapped_column(String(3), default="BRL", server_default="BRL")


def source_constraints():
    return (
        CheckConstraint("source_type IN ('synthetic', 'manual', 'import')", name="source_type"),
        CheckConstraint("length(trim(source_reference)) > 0", name="source_reference"),
    )


def tenant_reference(column: str, parent: str):
    return ForeignKeyConstraint(["company_id", column], [f"{parent}.company_id", f"{parent}.id"])


def traceable_constraints():
    return (
        *source_constraints(),
        tenant_reference("import_id", "imports"),
        CheckConstraint(
            "(import_id IS NULL AND source_row IS NULL AND source_type <> 'import') "
            "OR (import_id IS NOT NULL AND source_row IS NOT NULL AND source_row > 0 "
            "AND source_row = CAST(source_row AS INTEGER))",
            name="source_row",
        ),
    )


def monetary_constraints():
    return (
        *traceable_constraints(),
        CheckConstraint(
            "amount_cents >= 0 AND amount_cents = CAST(amount_cents AS BIGINT)",
            name="integer_cents",
        ),
        CheckConstraint("length(currency) = 3 AND currency = upper(currency)", name="currency"),
    )


def invoice_reference():
    return ForeignKeyConstraint(
        ["company_id", "invoice_id", "invoice_direction", "currency"],
        ["invoices.company_id", "invoices.id", "invoices.direction", "invoices.currency"],
    )


class Company(Record, Base):
    __tablename__ = "companies"
    __table_args__ = source_constraints()

    name: Mapped[str] = mapped_column(String(160))


class ImportBatch(TenantRecord, Base):
    __tablename__ = "imports"
    __table_args__ = (
        *source_constraints(),
        UniqueConstraint("company_id", "id"),
        Index("uq_imports_company_source", "company_id", "source_reference", unique=True),
        CheckConstraint("format IN ('csv', 'xlsx')", name="format"),
        CheckConstraint("status IN ('registered', 'completed', 'failed')", name="status"),
    )

    report: Mapped[dict | None] = mapped_column(JSON)
    filename: Mapped[str] = mapped_column(String(255))
    format: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16))


class Customer(TraceableRecord, Base):
    __tablename__ = "customers"
    __table_args__ = (*traceable_constraints(), UniqueConstraint("company_id", "id"))

    name: Mapped[str] = mapped_column(String(160))


class Supplier(TraceableRecord, Base):
    __tablename__ = "suppliers"
    __table_args__ = (*traceable_constraints(), UniqueConstraint("company_id", "id"))

    name: Mapped[str] = mapped_column(String(160))


class Invoice(MonetaryRecord, Base):
    __tablename__ = "invoices"
    __table_args__ = (
        *monetary_constraints(),
        tenant_reference("customer_id", "customers"),
        tenant_reference("supplier_id", "suppliers"),
        UniqueConstraint("company_id", "id", "direction", "currency"),
        CheckConstraint(
            "(direction = 'payable' AND supplier_id IS NOT NULL AND customer_id IS NULL) "
            "OR (direction = 'receivable' AND customer_id IS NOT NULL AND supplier_id IS NULL)",
            name="direction_party",
        ),
    )

    direction: Mapped[str] = mapped_column(String(16))
    customer_id: Mapped[UUID | None] = mapped_column(Uuid)
    supplier_id: Mapped[UUID | None] = mapped_column(Uuid)
    number: Mapped[str] = mapped_column(String(80))
    issued_on: Mapped[date]
    due_on: Mapped[date]
    receivable_status: Mapped[str] = mapped_column(
        String(12),
        CheckConstraint(
            "receivable_status IN ('unknown', 'open', 'cancelled') "
            "AND (direction = 'receivable' OR receivable_status = 'unknown')",
            name="receivable_status",
        ),
        server_default="unknown",
    )
    cancelled_on: Mapped[date | None] = mapped_column(CheckConstraint(
        "(receivable_status = 'cancelled' AND cancelled_on IS NOT NULL AND cancelled_on >= issued_on) "
        "OR (receivable_status <> 'cancelled' AND cancelled_on IS NULL)",
        name="receivable_cancellation",
    ))

    customer: Mapped[Customer | None] = relationship(viewonly=True)
    supplier: Mapped[Supplier | None] = relationship(viewonly=True)


class Payment(MonetaryRecord, Base):
    __tablename__ = "payments"
    __table_args__ = (
        *monetary_constraints(),
        invoice_reference(),
        CheckConstraint("invoice_direction = 'payable'", name="invoice_direction"),
    )

    invoice_id: Mapped[UUID] = mapped_column(Uuid)
    invoice_direction: Mapped[str] = mapped_column(String(16), default="payable", server_default="payable")
    paid_on: Mapped[date]

    invoice: Mapped[Invoice] = relationship(viewonly=True)


class Receipt(MonetaryRecord, Base):
    __tablename__ = "receipts"
    __table_args__ = (
        *monetary_constraints(),
        invoice_reference(),
        CheckConstraint("invoice_direction = 'receivable'", name="invoice_direction"),
        Index("uq_receipts_reversal_target", "company_id", "id", "invoice_id", "currency", unique=True),
        ForeignKeyConstraint(
            ["company_id", "reversal_of_id", "invoice_id", "currency"],
            ["receipts.company_id", "receipts.id", "receipts.invoice_id", "receipts.currency"],
            name="fk_receipts_reversal_original",
        ),
        CheckConstraint(
            "(movement_kind = 'reversal' AND reversal_of_id IS NOT NULL AND reversal_of_id <> id) "
            "OR (movement_kind IN ('receipt', 'credit_adjustment', 'debit_adjustment') "
            "AND reversal_of_id IS NULL)",
            name="financial_movement",
        ),
    )

    invoice_id: Mapped[UUID] = mapped_column(Uuid)
    invoice_direction: Mapped[str] = mapped_column(
        String(16), default="receivable", server_default="receivable"
    )
    received_on: Mapped[date]
    movement_kind: Mapped[str] = mapped_column(String(20), server_default="receipt")
    reversal_of_id: Mapped[UUID | None] = mapped_column(Uuid)

    invoice: Mapped[Invoice] = relationship(viewonly=True)


class Finding(TraceableRecord, Base):
    __tablename__ = "findings"
    __table_args__ = (*traceable_constraints(), UniqueConstraint("company_id", "id"))

    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24))


class Evidence(TraceableRecord, Base):
    __tablename__ = "evidence"
    __table_args__ = (*traceable_constraints(), tenant_reference("finding_id", "findings"))

    finding_id: Mapped[UUID] = mapped_column(Uuid)
    description: Mapped[str] = mapped_column(Text)

    finding: Mapped[Finding] = relationship(viewonly=True)


class QualityRun(TenantRecord, Base):
    __tablename__ = "quality_runs"
    __table_args__ = (UniqueConstraint("company_id", "id"), UniqueConstraint("company_id", "source_reference"))
    filename: Mapped[str] = mapped_column(String(255))
    sheet: Mapped[str] = mapped_column(String(255))
    original_file: Mapped[bytes] = mapped_column(LargeBinary)
    header: Mapped[list] = mapped_column(JSON)
    rows: Mapped[list] = mapped_column(JSON)
    problems: Mapped[list] = mapped_column(JSON)


class QualityDecision(TenantRecord, Base):
    __tablename__ = "quality_decisions"
    __table_args__ = (
        tenant_reference("run_id", "quality_runs"),
        UniqueConstraint("company_id", "run_id", "issue_id", "revision"),
    )
    run_id: Mapped[UUID] = mapped_column(Uuid)
    issue_id: Mapped[UUID] = mapped_column(Uuid)
    revision: Mapped[int]
    status: Mapped[str] = mapped_column(String(20))
    prior_status: Mapped[str] = mapped_column(String(20))
    note: Mapped[str] = mapped_column(String(500))


RECEIVABLE_STATUSES = ("new", "in_analysis", "confirmed", "discarded", "tracking", "resolved")


class ReceivableOpportunity(TenantRecord, Base):
    __tablename__ = "receivable_opportunities"
    __table_args__ = (
        *source_constraints(),
        UniqueConstraint("company_id", "id"),
        UniqueConstraint("company_id", "invoice_id"),
        invoice_reference(),
        CheckConstraint("invoice_direction = 'receivable'", name="invoice_direction"),
        CheckConstraint(f"status IN {RECEIVABLE_STATUSES}", name="status"),
        CheckConstraint("version >= 0", name="version"),
    )

    invoice_id: Mapped[UUID] = mapped_column(Uuid)
    invoice_direction: Mapped[str] = mapped_column(String(16), server_default="receivable")
    currency: Mapped[str] = mapped_column(String(3))
    status: Mapped[str] = mapped_column(String(16), server_default="new")
    version: Mapped[int] = mapped_column(server_default="0")
    evaluated_on: Mapped[date]
    snapshot_on: Mapped[date]
    rules_version: Mapped[str] = mapped_column(String(40))
    active: Mapped[bool]
    snapshot: Mapped[dict] = mapped_column(JSON)


class ReceivableDecision(TenantRecord, Base):
    __tablename__ = "receivable_decisions"
    __table_args__ = (
        *source_constraints(),
        tenant_reference("opportunity_id", "receivable_opportunities"),
        UniqueConstraint("company_id", "opportunity_id", "version"),
        CheckConstraint(f"status IN {RECEIVABLE_STATUSES}", name="status"),
        CheckConstraint(f"prior_status IN {RECEIVABLE_STATUSES}", name="prior_status"),
        CheckConstraint("version > 0 AND status <> prior_status", name="transition"),
    )

    opportunity_id: Mapped[UUID] = mapped_column(Uuid)
    version: Mapped[int]
    prior_status: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))
    note: Mapped[str] = mapped_column(String(500))
    reference_date: Mapped[date]
    rules_version: Mapped[str] = mapped_column(String(40))
    snapshot: Mapped[dict] = mapped_column(JSON)
