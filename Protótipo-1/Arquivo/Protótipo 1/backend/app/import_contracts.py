"""Canonical financial row shared by future CSV and XLSX readers."""

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

IMPORT_SCHEMA_VERSION = 1
XLSX_RECORDS_SHEET = "records"

Reference = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class FinancialImportRow(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    record_type: Literal["payable_invoice", "receivable_invoice", "payment", "receipt"]
    reference: Reference
    amount_cents: Annotated[int, Field(gt=0, le=2**63 - 1)]
    currency: Literal["BRL"]
    transaction_date: date
    due_date: date | None
    counterparty_reference: Reference | None
    invoice_reference: Reference | None

    @model_validator(mode="after")
    def validate_references(self) -> Self:
        if self.record_type in {"payable_invoice", "receivable_invoice"}:
            if self.due_date is None or self.counterparty_reference is None:
                raise ValueError("Invoice rows require a due date and a counterparty reference")
            if self.invoice_reference is not None:
                raise ValueError("Invoice rows must leave invoice_reference blank")
        elif self.invoice_reference is None or self.due_date is not None or self.counterparty_reference is not None:
            raise ValueError("Movement rows require an invoice reference and blank due and counterparty fields")
        return self
