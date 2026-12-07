"""Bounded readers and transactional import processing for the local demo."""

import csv
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import PurePosixPath
from uuid import uuid4
from zipfile import ZipFile

from openpyxl import load_workbook
from pydantic import ValidationError
from sqlalchemy import select

from app.db import models
from app.db.session import lock_company
from app.import_contracts import FinancialImportRow, XLSX_RECORDS_SHEET
from app.seed import DEMO_COMPANY_ID
from app.quality_rules import analyze, normalize_fields, parse_amount, parse_date

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 1000
FIELDS = tuple(FinancialImportRow.model_fields) + ("amount_brl", "category")


def read_table(name, data):
    extension = PurePosixPath(name).suffix.lower()
    try:
        if extension == ".csv":
            try:
                content = data.decode("utf-8-sig")
            except UnicodeError as error:
                raise ValueError("Salve o CSV com codificação UTF-8.") from error
            if "\x00" in content:
                raise ValueError("CSV contém caracteres inválidos.")
            delimiter = ";" if content.splitlines() and ";" in content.splitlines()[0] else ","
            return "CSV", collect(csv.reader(StringIO(content, newline=""), delimiter=delimiter, strict=True))
        if extension != ".xlsx":
            raise ValueError("Selecione um arquivo CSV ou XLSX.")
        with ZipFile(BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > 200 or sum(entry.file_size for entry in entries) > 16 * 1024 * 1024:
                raise ValueError("A estrutura expandida do XLSX excede o limite.")
            for entry in entries:
                key = entry.filename.lower()
                if "vba" in key or "macrosheet" in key or "externallink" in key:
                    raise ValueError("Macros e vínculos externos são proibidos.")
                if key == "[content_types].xml" and b"macroenabled" in archive.read(entry).lower():
                    raise ValueError("Planilhas habilitadas para macros são proibidas.")
        workbook = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
        try:
            if XLSX_RECORDS_SHEET in workbook.sheetnames:
                sheet = workbook[XLSX_RECORDS_SHEET]
            elif len(workbook.sheetnames) == 1:
                sheet = workbook.worksheets[0]
            else:
                raise ValueError("Use uma única aba ou nomeie a aba dos registros como records.")
            sheet.reset_dimensions()
            return sheet.title, collect(sheet.iter_rows(), spreadsheet=True)
        finally:
            workbook.close()
    except ValueError:
        raise
    except Exception as error:
        raise ValueError("Arquivo ilegível. Verifique o formato CSV UTF-8 ou XLSX.") from error


def collect(rows, spreadsheet=False):
    result = []
    line = 0
    while True:
        start = line + 1
        try:
            row = next(rows)
        except StopIteration:
            break
        line = start if spreadsheet else rows.line_num
        if line > MAX_ROWS + 1 or len(row) > 40:
            raise ValueError("Use até 1.000 linhas de dados e 40 colunas.")
        values = tuple(cell.value for cell in row) if spreadsheet else tuple(row)
        formula = spreadsheet and any(cell.data_type in {"f", "e"} for cell in row)
        if any(len(str(value)) > 500 for value in values if value is not None):
            raise ValueError("Uma célula ultrapassa 500 caracteres.")
        if values and (len(result) == 0 or any(value not in (None, "") for value in values)):
            result.append((start, values, formula))
    if len(result) < 2 or result[0][2]:
        raise ValueError("Inclua um cabeçalho e pelo menos uma linha de dados.")
    return result


def normalize(values, mapping):
    fields = normalize_fields(values, mapping)
    fields.pop("category", None)
    if any(isinstance(value, str) and value.startswith(("=", "+", "@")) for value in fields.values()):
        raise ValueError("Fórmulas e expressões não são permitidas.")
    reais = "amount_brl" in fields
    if reais and fields.get("currency") not in ("BRL", None, ""):
        raise ValueError("A coluna amount_brl é exclusiva da moeda BRL. Use amount_cents para outras moedas.")
    fields["amount_cents"] = parse_amount(fields.pop("amount_brl") if reais else fields["amount_cents"], reais)
    for key in ("transaction_date", "due_date", "cancelled_on"):
        fields[key] = parse_date(fields[key]) if fields.get(key) not in ("", None) else None
    for key in ("counterparty_reference", "invoice_reference", "invoice_status", "movement_kind", "reversal_of"):
        fields[key] = fields.get(key) or None
    return FinancialImportRow.model_validate(fields)


def reversal_target(session, company, row, invoice, new_receipts, reversal_amounts):
    source = f"import:receipt:{row.reversal_of}"
    original = new_receipts.get(source)
    if original is None:
        matches = session.scalars(select(models.Receipt).where(
            models.Receipt.company_id == company, models.Receipt.source_reference == source,
        ).limit(2)).all()
        if len(matches) != 1:
            raise ValueError("Referência inexistente ou ambígua para o recebimento estornado.")
        original = matches[0]
    if original.movement_kind != "receipt" or original.invoice_id != invoice.id or original.currency != row.currency:
        raise ValueError("Recebimento estornado incompatível com a fatura vinculada.")
    if row.transaction_date < original.received_on:
        raise ValueError("A data do estorno deve ser igual ou posterior à do recebimento original.")
    if original.id not in reversal_amounts:
        reversal_amounts[original.id] = sum(session.scalars(select(models.Receipt.amount_cents).where(
            models.Receipt.company_id == company, models.Receipt.reversal_of_id == original.id,
        )))
    reversed_amount = reversal_amounts[original.id] + row.amount_cents
    if reversed_amount > original.amount_cents:
        raise ValueError("Os estornos excedem o valor do recebimento original.")
    reversal_amounts[original.id] = reversed_amount
    return original.id


def prepare(session, name, data, custom, save):
    sheet, table = read_table(name, data)
    header = [str(cell or "").strip() for cell in table[0][1]]
    if not all(header) or len(set(header)) != len(header):
        raise ValueError("Os títulos das colunas devem ser preenchidos e únicos.")
    suggestions = {field: header.index(field) for field in FIELDS if field in header}
    mapping = suggestions if custom is None else custom
    required = {"record_type", "reference", "currency", "transaction_date"}
    valid = (required <= mapping.keys() and len({"amount_cents", "amount_brl"} & mapping.keys()) == 1)
    response = {"filename": name, "sheet": sheet, "columns": header, "mapping": mapping, "ready": valid, "rows": []}
    if any(index >= len(header) for index in mapping.values()):
        raise ValueError("Uma coluna mapeada não existe no arquivo.")
    if not valid:
        return response
    fingerprint = "sha256:" + sha256(data).hexdigest()
    company = DEMO_COMPANY_ID
    if save:
        lock_company(session, company)
    if session.scalar(select(models.ImportBatch.id).where(
        models.ImportBatch.company_id == company, models.ImportBatch.source_reference == fingerprint,
    )):
        raise FileExistsError("Este arquivo já foi importado.")
    origin = {"company_id": company, "source_type": "import"}
    batch = models.ImportBatch(
        **origin, filename=name, source_reference=fingerprint,
        format=name.rsplit(".", 1)[-1].lower(), status="completed",
    )
    normalized = []
    for line, values, formula in table[1:]:
        try:
            if formula:
                raise ValueError("A linha contém uma fórmula ou erro de planilha.")
            if len(values) > len(header) and any(value not in (None, "") for value in values[len(header):]):
                raise ValueError("A linha contém dados fora das colunas do cabeçalho.")
            normalized.append((line, normalize(values, mapping)))
        except ValidationError as error:
            errors = error.errors()
            if errors and not errors[0]["loc"]:
                reason = str(errors[0]["ctx"]["error"])
            else:
                fields = ", ".join(str(item["loc"][0]) for item in errors)
                reason = f"Confira os campos: {fields}."
            response["rows"].append({"line": line, "error": reason})
        except ValueError as error:
            response["rows"].append({"line": line, "error": str(error)})

    def lookup(model, field, key):
        ids = session.scalars(select(model.id).where(model.company_id == company, field == key).limit(2)).all()
        if len(ids) != 1:
            raise ValueError(f"Referência inexistente ou ambígua: {key}.")
        return ids[0]

    new_invoices = {}
    new_receipts = {}
    reversal_amounts = {}
    records = []
    seen = set()
    # Parents precede movements and receipts precede their reversals, independent of file line order.
    for line, row in sorted(normalized, key=lambda item: (
        item[1].invoice_reference is not None, item[1].movement_kind == "reversal",
    )):
        reference = f"import:{row.record_type}:{row.reference}"
        common = {**origin, "source_reference": reference, "source_row": line,
                  "amount_cents": row.amount_cents, "currency": row.currency}
        try:
            if row.invoice_reference is None:
                model = models.Invoice
                payable = row.record_type == "payable_invoice"
                party = models.Supplier if payable else models.Customer
                party_id = lookup(party, party.source_reference, row.counterparty_reference)
                direction = "payable" if payable else "receivable"
                if row.reference in new_invoices or session.scalar(select(models.Invoice.id).where(
                    models.Invoice.company_id == company, models.Invoice.number == row.reference,
                ).limit(1)):
                    raise ValueError("Já existe uma fatura com essa referência.")
                record = model(**common, id=uuid4(), number=row.reference, direction=direction,
                               issued_on=row.transaction_date, due_on=row.due_date,
                               receivable_status=row.invoice_status or "unknown", cancelled_on=row.cancelled_on,
                               **({"supplier_id": party_id} if payable else {"customer_id": party_id}))
                new_invoices[row.reference] = record
            else:
                paid = row.record_type == "payment"
                model = models.Payment if paid else models.Receipt
                direction = "payable" if paid else "receivable"
                if reference in seen or session.scalar(select(model.id).where(
                    model.company_id == company, model.source_reference == reference,
                ).limit(1)):
                    raise ValueError("Já existe um movimento com essa referência.")
                invoice = new_invoices.get(row.invoice_reference)
                if invoice is None:
                    invoice = session.get(models.Invoice, lookup(models.Invoice, models.Invoice.number, row.invoice_reference))
                if invoice.direction != direction or invoice.currency != row.currency:
                    raise ValueError("Tipo ou moeda incompatível com a fatura vinculada.")
                movement = {**common, "invoice_id": invoice.id, "invoice_direction": direction}
                if paid:
                    record = model(**movement, paid_on=row.transaction_date)
                else:
                    target = reversal_target(session, company, row, invoice, new_receipts, reversal_amounts) if row.reversal_of else None
                    record = model(**movement, id=uuid4(), received_on=row.transaction_date,
                                   movement_kind=row.movement_kind or "receipt", reversal_of_id=target)
                    new_receipts[reference] = record
            seen.add(reference)
            records.append(record)
            response["rows"].append({"line": line, "reference": row.reference, "type": row.record_type,
                                     "amount_cents": str(row.amount_cents), "currency": row.currency,
                                     "date": row.transaction_date.isoformat()})
        except ValueError as error:
            response["rows"].append({"line": line, "error": str(error)})
    response["rows"].sort(key=lambda row: row["line"])
    response.update(accepted=len(records), rejected=len(response["rows"]) - len(records), fingerprint=fingerprint)
    if save:
        quality_rows, problems = analyze(company, fingerprint, table, mapping, response["rows"])
        run = models.QualityRun(company_id=company, source_reference=fingerprint, source_type="import",
                                filename=name, sheet=sheet, original_file=data, header=header,
                                rows=quality_rows, problems=problems)
        session.add(run)
        batch.status = "completed" if records else "failed"
        batch.report = {"sheet": sheet, "rows": response["rows"], "accepted": response["accepted"], "rejected": response["rejected"]}
        session.add(batch)
        session.flush()
        for record in records:
            record.import_id = batch.id
            session.add(record)
            session.flush()
        session.commit()
        response["id"] = str(batch.id)
    return response
