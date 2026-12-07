from datetime import date

import pytest
from pydantic import ValidationError

from app.import_contracts import FinancialImportRow


@pytest.fixture
def invoice_row() -> dict[str, object]:
    return {
        "record_type": "payable_invoice",
        "reference": "SYN-001",
        "amount_cents": 9_007_199_254_740_993,
        "currency": "BRL",
        "transaction_date": date(2026, 11, 10),
        "due_date": date(2026, 12, 10),
        "counterparty_reference": "SYN-SUP-001",
        "invoice_reference": None,
    }


def test_invoice_and_movement_rows_keep_exact_cents(invoice_row: dict[str, object]) -> None:
    invoice = FinancialImportRow.model_validate(invoice_row)
    movement = FinancialImportRow.model_validate({
        **invoice_row,
        "record_type": "payment",
        "reference": "SYN-PMT-001",
        "due_date": None,
        "counterparty_reference": None,
        "invoice_reference": invoice.reference,
    })
    assert invoice.amount_cents == movement.amount_cents == 9_007_199_254_740_993


@pytest.mark.parametrize("amount", [True, 1.25, 1.0, "100", 0, -1, 2**63])
def test_invalid_money_is_rejected(invoice_row: dict[str, object], amount: object) -> None:
    with pytest.raises(ValidationError, match="amount_cents"):
        FinancialImportRow.model_validate({**invoice_row, "amount_cents": amount})


@pytest.mark.parametrize("fields", [
    {"counterparty_reference": None},
    {"due_date": None},
    {"invoice_reference": "SYN-002"},
    {"record_type": "receipt"},
    {"company_id": "from-untrusted-file"},
])
def test_invalid_record_shape_is_rejected(invoice_row: dict[str, object], fields: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        FinancialImportRow.model_validate({**invoice_row, **fields})
