"""Load the deterministic Nexora demo fixture into an already migrated database."""

from datetime import UTC, date, datetime, time, timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models
from app.db.session import database_url, new_session


SEED_REFERENCE = "seed:nexora-demo:v1"
DEMO_DATE = date(2026, 12, 7)
DEMO_TIMESTAMP = datetime.combine(DEMO_DATE, time(12), tzinfo=UTC)
OPEN_INVOICES = {6, 17, 29, 38, 47}
SPLIT_INVOICES = {8, 19, 31, 42}


def _demo_id(key: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"{SEED_REFERENCE}:{key}")


DEMO_COMPANY_ID = _demo_id("company")
DEMO_IMPORT_ID = _demo_id("manifest")


def _origin(key: str) -> dict:
    return {
        "id": _demo_id(key),
        "source_type": "synthetic",
        "source_reference": f"{SEED_REFERENCE}:{key}",
        "created_at": DEMO_TIMESTAMP,
        "updated_at": DEMO_TIMESTAMP,
    }


def _row(key: str, source_row: int) -> dict:
    return {
        **_origin(key),
        "company_id": DEMO_COMPANY_ID,
        "import_id": DEMO_IMPORT_ID,
        "source_row": source_row,
    }


def _add_missing(session: Session, model, records) -> None:
    existing = {
        row.id: row
        for row in session.scalars(select(model).where(model.id.in_([record.id for record in records])))
    }
    for record in records:
        row = existing.get(record.id)
        if row is None:
            session.add(record)
        elif (
            row.source_type != "synthetic"
            or row.source_reference != record.source_reference
            or getattr(row, "company_id", None) != getattr(record, "company_id", None)
        ):
            raise ValueError(f"Demo identity is already in use: {record.id}")
    session.flush()


def _invoices(direction: str, counterparties: list) -> list[models.Invoice]:
    payable = direction == "payable"
    prefix, first_row, base_cents = ("P", 51, 125_001) if payable else ("R", 101, 195_001)
    invoices = []
    for index in range(1, 51):
        # Rows 5 and 6 share the business details, with distinct identities and sources.
        template = 5 if index == 6 else index
        party = counterparties[(template - 1) % len(counterparties)]
        issued_on = DEMO_DATE - timedelta(days=3 + 4 * template)
        number = f"DEMO-{prefix}-{index:03d}"
        invoices.append(
            models.Invoice(
                **_row(f"invoice:{number}", first_row + index - 1),
                direction=direction,
                supplier_id=party.id if payable else None,
                customer_id=None if payable else party.id,
                number=number,
                issued_on=issued_on,
                due_on=issued_on + timedelta(days=30),
                amount_cents=base_cents + 10_010 * template,
                currency="BRL",
            )
        )
    return invoices


def _settlements(index: int, amount_cents: int) -> tuple[tuple[int, int], ...]:
    if index in OPEN_INVOICES:
        return ()
    if index == 1:
        # Two otherwise identical postings with distinct IDs and provenance.
        return ((amount_cents // 2, 3), (amount_cents // 2, 3))
    if index == 2:
        return ((amount_cents * 2 // 5, 4),)
    if index == 3:
        return ((amount_cents + 157, 5),)
    if index == 4:
        return ((amount_cents - 201, 5),)
    if index in SPLIT_INVOICES:
        first = amount_cents * 7 // 10
        return ((first, 3), (amount_cents - first, 5))
    return ((amount_cents, 5),)


def _movements(direction: str, invoices: list[models.Invoice]) -> list:
    if direction == "payable":
        model, kind, date_field, first_row = models.Payment, "payment", "paid_on", 151
    else:
        model, kind, date_field, first_row = models.Receipt, "receipt", "received_on", 201

    movements = []
    for index, invoice in enumerate(invoices, 1):
        for posting, (amount, days) in enumerate(_settlements(index, invoice.amount_cents), 1):
            movements.append(
                model(
                    **_row(f"{kind}:{invoice.number}:{posting}", first_row + len(movements)),
                    **{date_field: invoice.issued_on + timedelta(days=days)},
                    invoice_id=invoice.id,
                    invoice_direction=direction,
                    amount_cents=amount,
                    currency=invoice.currency,
                )
            )
    return movements


def seed_demo(session: Session) -> UUID:
    """Add missing fixture rows without rewriting existing data or committing."""
    _add_missing(
        session,
        models.Company,
        [models.Company(**_origin("company"), name="Nexora Demo Company")],
    )
    _add_missing(
        session,
        models.ImportBatch,
        [
            models.ImportBatch(
                **_origin("manifest"),
                company_id=DEMO_COMPANY_ID,
                filename="nexora-demo-v1.csv",
                format="csv",
                status="registered",
            )
        ],
    )

    customers = [
        models.Customer(**_row(f"customer:{index:02d}", index), name=f"Cliente Demo {index:02d}")
        for index in range(1, 31)
    ]
    suppliers = [
        models.Supplier(
            **_row(f"supplier:{index:02d}", 30 + index), name=f"Fornecedor Demo {index:02d}"
        )
        for index in range(1, 21)
    ]
    _add_missing(session, models.Customer, customers)
    _add_missing(session, models.Supplier, suppliers)

    payable = _invoices("payable", suppliers)
    receivable = _invoices("receivable", customers)
    _add_missing(session, models.Invoice, payable + receivable)
    _add_missing(session, models.Payment, _movements("payable", payable))
    _add_missing(session, models.Receipt, _movements("receivable", receivable))
    return DEMO_COMPANY_ID


def main() -> None:
    url = database_url()
    if (
        url.get_backend_name() != "sqlite"
        or url.database in (None, "", ":memory:")
        or url.database.startswith("file:")
    ):
        raise SystemExit("The demo seeder requires a local SQLite database file.")
    with new_session() as session, session.begin():
        company_id = seed_demo(session)
    print(f"Nexora Demo Company fixture ready ({company_id}).")


if __name__ == "__main__":
    main()
