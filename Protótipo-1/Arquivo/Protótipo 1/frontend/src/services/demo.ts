import { fetchNexoraApi } from "./api";

const companiesPath = "/api/v1/internal/companies";
const resourceNames = [
  "customers", "suppliers", "invoices", "payments", "receipts", "imports", "findings", "evidence",
] as const;

type ResourceName = (typeof resourceNames)[number];
type JsonObject = Record<string, unknown>;

type Company = {
  id: string;
  name: string;
  counts: Record<ResourceName, number>;
};

type SourcedRecord = {
  id: string;
  source_reference: string;
};

type WithAmount = {
  amount_cents: string;
  currency: string;
};

type Counterparty = SourcedRecord & { name: string };

export type Invoice = SourcedRecord & WithAmount & {
  number: string;
  direction: "payable" | "receivable";
  due_on: string | null;
  customer_id: string | null;
  supplier_id: string | null;
};

type Payment = SourcedRecord & WithAmount & { invoice_id: string; paid_on: string };
const receiptKinds = ["receipt", "reversal", "credit_adjustment", "debit_adjustment"] as const;
export type ReceiptKind = (typeof receiptKinds)[number];
type Receipt = SourcedRecord & WithAmount & {
  invoice_id: string;
  received_on: string;
  movement_kind?: ReceiptKind;
};
type ImportRecord = SourcedRecord & { filename: string; format: string; status: string };

export type DemoDashboard = {
  company: Company;
  customers: Counterparty[];
  suppliers: Counterparty[];
  invoices: Invoice[];
  payments: Payment[];
  receipts: Receipt[];
  imports: ImportRecord[];
};

function isObject(value: unknown): value is JsonObject {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isCount(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}

function isCompany(value: unknown): value is Company {
  if (!isObject(value) || typeof value.id !== "string" || typeof value.name !== "string") {
    return false;
  }

  const counts = value.counts;
  return isObject(counts) && resourceNames.every((name) => isCount(counts[name]));
}

function isSourced(value: unknown): value is SourcedRecord & JsonObject {
  return isObject(value) && typeof value.id === "string" && typeof value.source_reference === "string";
}

function isCounterparty(value: unknown): value is Counterparty {
  return isSourced(value) && typeof value.name === "string";
}

function hasAmount(value: JsonObject): value is WithAmount & JsonObject {
  return typeof value.amount_cents === "string" && /^\d+$/.test(value.amount_cents) &&
    typeof value.currency === "string" && /^[A-Z]{3}$/.test(value.currency);
}

function isDate(value: unknown): value is string {
  return typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value) &&
    !Number.isNaN(Date.parse(value));
}

function isInvoice(value: unknown): value is Invoice {
  return isSourced(value) && hasAmount(value) && typeof value.number === "string" &&
    (value.direction === "payable" || value.direction === "receivable") &&
    (value.due_on === null || isDate(value.due_on)) &&
    (value.customer_id === null || typeof value.customer_id === "string") &&
    (value.supplier_id === null || typeof value.supplier_id === "string");
}

function isPayment(value: unknown): value is Payment {
  return isSourced(value) && hasAmount(value) && typeof value.invoice_id === "string" &&
    isDate(value.paid_on);
}

function isReceipt(value: unknown): value is Receipt {
  return isSourced(value) && hasAmount(value) && typeof value.invoice_id === "string" &&
    isDate(value.received_on) &&
    (value.movement_kind === undefined || receiptKinds.some((kind) => kind === value.movement_kind));
}

function isImport(value: unknown): value is ImportRecord {
  return isSourced(value) && typeof value.filename === "string" &&
    typeof value.format === "string" && typeof value.status === "string";
}

async function getRecords<T>(companyId: string, resource: ResourceName, validate: (value: unknown) => value is T) {
  const items: T[] = [];
  for (let offset = 0; ; offset += 100) {
    const result = await fetchNexoraApi(
      `${companiesPath}/${encodeURIComponent(companyId)}/${resource}?limit=100&offset=${offset}`,
    );
    if (!isObject(result) || !isCount(result.total) || !Array.isArray(result.items) || !result.items.every(validate)) {
      return null;
    }
    items.push(...result.items);
    if (items.length >= result.total || result.items.length < 100) return items;
  }
}

export async function getDemoDashboard(): Promise<DemoDashboard | null> {
  const company = await fetchNexoraApi(`${companiesPath}/demo`);
  if (!isCompany(company)) return null;

  const [customers, suppliers, invoices, payments, receipts, imports] = await Promise.all([
    getRecords(company.id, "customers", isCounterparty),
    getRecords(company.id, "suppliers", isCounterparty),
    getRecords(company.id, "invoices", isInvoice),
    getRecords(company.id, "payments", isPayment),
    getRecords(company.id, "receipts", isReceipt),
    getRecords(company.id, "imports", isImport),
  ]);

  if (!customers || !suppliers || !invoices || !payments || !receipts || !imports) return null;

  return { company, customers, suppliers, invoices, payments, receipts, imports };
}
