"""Financial normalization and findings for an explicitly submitted import."""

from datetime import date, datetime
from decimal import Decimal
import re
import unicodedata
from uuid import uuid5, NAMESPACE_URL

from app.import_contracts import SUPPORTED_CURRENCIES


SEVERITIES = ("critical", "high", "medium", "low")
KINDS = {
    "fatura a pagar": "payable_invoice", "fatura a receber": "receivable_invoice",
    "pagamento": "payment", "recebimento": "receipt",
}
INVOICE_STATUSES = {"em aberto": "open", "aberta": "open", "cancelada": "cancelled"}
MOVEMENT_KINDS = {
    "recebimento": "receipt", "estorno": "reversal",
    "ajuste a credito": "credit_adjustment", "ajuste a debito": "debit_adjustment",
}
CATEGORIES = {"operacional": "operacional", "servicos": "serviços", "produtos": "produtos",
              "tributos": "tributos", "financeiro": "financeiro", "outros": "outros"}


def clean(value):
    return " ".join(unicodedata.normalize("NFC", value).split()) if isinstance(value, str) else value


def key(value):
    return "".join(c for c in unicodedata.normalize("NFD", str(value).casefold()) if not unicodedata.combining(c))


def parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raw = str(value).strip()
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw):
            return date.fromisoformat(raw)
        if re.fullmatch(r"[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}", raw):
            day, month, year = map(int, raw.split("/"))
            return date(year, day, month) if month > 12 else date(year, month, day)
    except ValueError:
        pass
    raise ValueError("Data inválida. Use DD/MM/AAAA ou AAAA-MM-DD.")


def parse_amount(value, reais):
    raw = str(value).strip()
    if reais:
        raw = raw.removeprefix("R$").strip()
        if isinstance(value, float):
            normalized = raw
            if not re.fullmatch(r"-?[0-9]{1,15}(?:\.[0-9]{1,2})?", normalized):
                raise ValueError("Valor XLSX inválido. Use texto para preservar os dígitos.")
        elif re.fullmatch(r"-?[0-9]+", raw):
            normalized = raw
        elif re.fullmatch(r"-?(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+),[0-9]{1,2}", raw):
            normalized = raw.replace(".", "").replace(",", ".")
        elif re.fullmatch(r"-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)\.[0-9]{1,2}", raw):
            normalized = raw.replace(",", "")
        elif re.fullmatch(r"-?[0-9]{1,3}[.,][0-9]{3}", raw):
            raise ValueError("Separador monetário ambíguo. Informe duas casas decimais.")
        elif re.fullmatch(r"-?[0-9]{1,3}(?:\.[0-9]{3}){2,}", raw):
            normalized = raw.replace(".", "")
        elif re.fullmatch(r"-?[0-9]{1,3}(?:,[0-9]{3}){2,}", raw):
            normalized = raw.replace(",", "")
        else:
            raise ValueError("Valor monetário inválido. Use até duas casas decimais.")
        if len(normalized.lstrip("-").split(".")[0]) > 17:
            raise ValueError("Valor em reais fora do limite.")
        return int(Decimal(normalized) * 100)
    if not re.fullmatch(r"-?[0-9]{1,19}", raw):
        raise ValueError("O valor em centavos deve ser um número inteiro.")
    return int(raw)


def normalize_fields(values, mapping):
    fields = {field: clean(values[index]) if index < len(values) else None for field, index in mapping.items()}
    for field, aliases in (("record_type", KINDS), ("invoice_status", INVOICE_STATUSES), ("movement_kind", MOVEMENT_KINDS)):
        if fields.get(field):
            raw = key(fields[field])
            fields[field] = aliases.get(raw, raw)
    if fields.get("currency"):
        value = key(fields["currency"])
        fields["currency"] = "BRL" if value in {"r$", "real", "reais"} else value.upper()
    return fields


def analyze(company, fingerprint, table, mapping, outcomes):
    rows = []
    problems = []
    by_line = {result["line"]: result for result in outcomes}
    for line, values, formula in table[1:]:
        original = [str(value) if value is not None else None for value in values]
        fields = normalize_fields(values, mapping)
        normalized = {name: str(value) if value is not None else None for name, value in fields.items()}
        result = by_line[line]

        def issue(field, category, severity, reason, suggestion):
            idx = mapping.get(field)
            identifier = uuid5(NAMESPACE_URL, f"{company}:{fingerprint}:{line}:{field}:{category}")
            problems.append({"id": str(identifier), "line": line, "record": normalized.get("reference"),
                             "field": field, "category": category, "severity": severity,
                             "original": original[idx] if idx is not None and idx < len(original) else None,
                             "normalized": normalized.get(field), "reason": reason, "suggestion": suggestion})

        if formula:
            issue("linha", "segurança", "critical", "Fórmula ou erro de planilha.", "Envie valores literais.")
            rows.append({"line": line, "original": original, "normalized": {}, "accepted": False})
            continue
        for field in ("record_type", "reference", "currency", "transaction_date"):
            if not fields.get(field):
                issue(field, "obrigatoriedade", "critical", "Campo obrigatório vazio.", "Preencha o campo na origem.")
        for field in ("reference", "counterparty_reference", "invoice_reference", "reversal_of"):
            value = fields.get(field)
            if value and (len(str(value)) > 120 or not re.fullmatch(r"[\w .:/-]+", str(value))):
                issue(field, "documento", "high", "Identificador fora do formato aceito.", "Confirme a referência com o documento original.")
        for field in ("transaction_date", "due_date", "cancelled_on"):
            value = fields.get(field)
            if value:
                try:
                    normalized[field] = parse_date(value).isoformat()
                    if isinstance(value, str) and re.fullmatch(r"(?:0?[1-9]|1[0-2])/(?:0?[1-9]|1[0-2])/[0-9]{4}", value):
                        issue(field, "ambiguidade", "medium", "Data aceita pela convenção brasileira, mas compatível com dois formatos.", "Confirme a data em AAAA-MM-DD.")
                except ValueError as error:
                    normalized[field] = None
                    issue(field, "data", "critical", str(error), "Confira a data no documento.")
        amount_field = "amount_brl" if "amount_brl" in mapping else "amount_cents"
        try:
            amount = parse_amount(fields.get(amount_field), amount_field == "amount_brl")
            normalized[amount_field] = str(amount)
            if amount <= 0:
                issue(amount_field, "valor", "medium", "Valor não positivo pode indicar estorno ou ajuste.", "Confirme a natureza antes de lançar no livro.")
        except ValueError as error:
            normalized[amount_field] = None
            issue(amount_field, "ambiguidade" if "ambíguo" in str(error) else "valor", "critical", str(error), "Informe o valor com casas decimais explícitas.")
        currencies = ("BRL",) if amount_field == "amount_brl" else SUPPORTED_CURRENCIES
        if fields.get("currency") and fields["currency"] not in currencies:
            issue("currency", "moeda", "high", "Moeda incompatível com a coluna de valor.",
                  "Use amount_cents para BRL, USD ou EUR. A coluna amount_brl é exclusiva de BRL.")
        if fields.get("category"):
            category = CATEGORIES.get(key(fields["category"]))
            normalized["category"] = category
            if not category:
                issue("category", "categoria", "medium", "Categoria financeira desconhecida.", "Classifique entre operacional, serviços, produtos, tributos, financeiro ou outros.")
        due, issued = normalized.get("due_date"), normalized.get("transaction_date")
        if due and issued and due < issued:
            issue("due_date", "vencimento", "high", "Vencimento anterior à emissão.", "Confira a emissão e o vencimento.")
        for field, index in mapping.items():
            raw = original[index] if index < len(original) else None
            if isinstance(raw, str) and clean(raw) != raw:
                issue(field, "formatação", "low", "Espaços ou composição Unicode foram padronizados.", "Confira o texto normalizado.")
        if result.get("error"):
            reason = result["error"]
            duplicate = "Já existe" in reason
            relationship = "Referência inexistente" in reason or "incompatível com a fatura" in reason
            held_adjustment = normalized.get(amount_field) is not None and any(
                p["line"] == line and p["category"] == "valor" and p["severity"] == "medium" for p in problems
            )
            if not held_adjustment:
                field = "reference" if duplicate else "invoice_reference" if relationship else "linha"
                issue(field, "duplicidade" if duplicate else "vínculo" if relationship else "integridade",
                      "high" if duplicate or relationship else "critical", reason,
                      "Confira os dados e vínculos antes de reenviar.")
        rows.append({"line": line, "original": original, "normalized": normalized, "accepted": not result.get("error")})
    return rows, problems


def summarize(rows, problems):
    penalties = {"critical": 100, "high": 40, "medium": 20, "low": 5}
    by_line = {}
    for problem in problems:
        line = problem["line"]
        by_line[line] = max(by_line.get(line, 0), penalties[problem["severity"]])
    counts = {severity: sum(p["severity"] == severity for p in problems) for severity in SEVERITIES}
    return {"total": len(rows), "valid": len(rows) - len(by_line), "inconsistent": len(by_line),
            "duplicates": len({p["line"] for p in problems if p["category"] == "duplicidade"}),
            "score": (100 * len(rows) - sum(by_line.values())) // len(rows) if rows else None,
            "severity": counts}
