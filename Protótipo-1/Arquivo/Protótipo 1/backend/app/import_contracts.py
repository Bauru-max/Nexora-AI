"""Canonical financial row shared by the CSV and XLSX readers."""

from datetime import date
from typing import Annotated, Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

IMPORT_SCHEMA_VERSION = 2
XLSX_RECORDS_SHEET = "records"

Reference = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
SupportedCurrency = Literal["BRL", "USD", "EUR"]
SUPPORTED_CURRENCIES = get_args(SupportedCurrency)


class FinancialImportRow(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    record_type: Literal["payable_invoice", "receivable_invoice", "payment", "receipt"]
    reference: Reference
    amount_cents: Annotated[int, Field(gt=0, le=2**63 - 1)]
    currency: SupportedCurrency
    transaction_date: date
    due_date: date | None
    counterparty_reference: Reference | None
    invoice_reference: Reference | None
    invoice_status: Literal["open", "cancelled"] | None = None
    cancelled_on: date | None = None
    movement_kind: Literal["receipt", "reversal", "credit_adjustment", "debit_adjustment"] | None = None
    reversal_of: Reference | None = None

    @model_validator(mode="after")
    def validate_references(self) -> Self:
        if self.record_type in {"payable_invoice", "receivable_invoice"}:
            if self.due_date is None or self.counterparty_reference is None:
                raise ValueError("Faturas exigem vencimento e referência da contraparte.")
            if self.invoice_reference is not None:
                raise ValueError("Deixe a referência da fatura vinculada em branco na linha da própria fatura.")
        elif self.invoice_reference is None or self.due_date is not None or self.counterparty_reference is not None:
            raise ValueError("Movimentos exigem referência da fatura vinculada e vencimento e contraparte em branco.")
        if self.record_type != "receivable_invoice" and (self.invoice_status is not None or self.cancelled_on is not None):
            raise ValueError("Situação da fatura e data de cancelamento são exclusivas de faturas a receber.")
        if self.invoice_status == "cancelled":
            if self.cancelled_on is None or self.cancelled_on < self.transaction_date:
                raise ValueError("Faturas canceladas exigem data de cancelamento igual ou posterior à emissão.")
        elif self.cancelled_on is not None:
            raise ValueError("Informe data de cancelamento somente para faturas canceladas.")
        if self.record_type != "receipt" and (self.movement_kind is not None or self.reversal_of is not None):
            raise ValueError("Natureza do movimento e referência estornada são exclusivas de recebimentos.")
        if self.movement_kind == "reversal":
            if self.reversal_of is None or self.reversal_of == self.reference:
                raise ValueError("Estornos exigem a referência de um recebimento original distinto.")
        elif self.reversal_of is not None:
            raise ValueError("Informe a referência do recebimento original somente para estornos.")
        return self
