export const bucketLabels = {
  future: "A vencer",
  due_today: "Vence hoje",
  overdue_1_7: "1 a 7 dias",
  overdue_8_15: "8 a 15 dias",
  overdue_16_30: "16 a 30 dias",
  overdue_31_60: "31 a 60 dias",
  overdue_61_90: "61 a 90 dias",
  overdue_91_plus: "Mais de 90 dias",
};

export const statusLabels = {
  new: "Nova",
  in_analysis: "Em análise",
  confirmed: "Confirmada",
  discarded: "Descartada",
  tracking: "Em acompanhamento",
  resolved: "Resolvida",
};

export const priorityLabels = { critical: "Crítica", high: "Alta", medium: "Média", low: "Baixa" };
export const confidenceLabels = { high: "Alta", medium: "Média", low: "Baixa" };
export const evidenceLabels: Record<string, string> = {
  invoice: "Fatura", receipt: "Recebimento", reversal: "Estorno",
  credit_adjustment: "Ajuste de crédito", debit_adjustment: "Ajuste de débito",
  cancellation: "Cancelamento", rejected_import: "Linha rejeitada na importação",
};

export type Bucket = keyof typeof bucketLabels;
export type OpportunityStatus = keyof typeof statusLabels;

export type Evidence = {
  kind: string;
  record_id: string | null;
  transaction_date: string | null;
  amount_cents: string | null;
  currency: string | null;
  filename: string | null;
  sheet: string | null;
  line: number | null;
  reference: string | null;
  reversal_of_id: string | null;
};

type HistoryEvent = {
  prior_status: OpportunityStatus | null;
  status: OpportunityStatus;
  note: string | null;
  version: number;
  created_at: string;
  reference_date: string;
  rules_version: string;
};

export type Workflow = { status: OpportunityStatus; version: number; history: HistoryEvent[] };

export type Opportunity = Workflow & {
  id: string;
  persisted: boolean;
  active: boolean;
  snapshot_on: string;
  invoice_id: string;
  customer_id: string;
  customer: string;
  document: string;
  original_cents: string;
  received_cents: string;
  pending_cents: string;
  currency: string;
  issued_on: string | null;
  due_on: string;
  days_overdue: number;
  bucket: Bucket;
  priority: keyof typeof priorityLabels;
  priority_basis?: {
    customer_overdue_count: number;
    customer_concentration_percent: number;
  };
  confidence: keyof typeof confidenceLabels;
  reason: string;
  recommendations: string[];
  evidence: Evidence[];
};

export type CurrencyReport = {
  currency: string;
  analyzed_cents: string;
  received_cents: string;
  pending_cents: string;
  overdue_cents: string;
  future_cents: string;
  due_today_cents: string;
  eligible_principal_cents: string;
  overdue_count: number;
  pending_customer_count: number;
  delinquency_rate_percent: number | null;
  average_days_overdue: number | null;
  aging: { bucket: Bucket; pending_cents: string; invoice_count: number }[];
  ranking: {
    customer_id: string; customer: string; pending_cents: string; overdue_cents: string;
    overdue_count: number; concentration_percent: number;
  }[];
};

export type Review = {
  invoice_id: string | null;
  customer: string | null;
  document: string | null;
  currency: string | null;
  reason: string;
  quality_run_id?: string;
  evidence: Evidence[];
};

export type Report = {
  reference_date: string;
  rules_version: string;
  currencies: CurrencyReport[];
  opportunities: Opportunity[];
  inactive_opportunities?: Opportunity[];
  reviews: Review[];
};

const centsPerUnit = BigInt(100);
const moneyFormats = new Map<string, Intl.NumberFormat>();

export function formatMoney(cents: string, currency: string): string {
  let formatter = moneyFormats.get(currency);
  if (!formatter) {
    formatter = new Intl.NumberFormat("pt-BR", {
      style: "currency", currency, minimumFractionDigits: 2, maximumFractionDigits: 2,
    });
    moneyFormats.set(currency, formatter);
  }
  const value = BigInt(cents);
  const negative = value < 0;
  const absolute = negative ? -value : value;
  const units = absolute / centsPerUnit;
  const signedUnits = negative ? (units === BigInt(0) ? -0 : -units) : units;
  const fraction = (absolute % centsPerUnit).toString().padStart(2, "0");
  return formatter.formatToParts(signedUnits).map((part) => part.type === "fraction" ? fraction : part.value).join("");
}

export function parseAmount(value: string): bigint | null {
  const match = /^(\d{1,21})(?:[,.](\d{1,2}))?$/.exec(value.trim());
  if (!match) return null;
  const [, units, fraction = ""] = match;
  return BigInt(units) * centsPerUnit + BigInt(fraction.padEnd(2, "0"));
}

export const formatNumber = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });
const percentFormat = new Intl.NumberFormat("pt-BR", { style: "percent", maximumFractionDigits: 2 });

export function formatPercent(value: number | null) {
  return value === null ? "—" : percentFormat.format(value / 100);
}

export function formatDate(value: string | null) {
  return value ? value.split("-").reverse().join("/") : "—";
}

export function searchKey(value: string) {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("pt-BR").trim();
}

export class ReceivablesRequestError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export async function requestReceivables<T>(path = "", options?: RequestInit): Promise<T> {
  const response = await fetch("/api/receivables" + path, { cache: "no-store", ...options });
  const data = await response.json().catch(() => null);
  if (data === null) throw new ReceivablesRequestError("Central de recebimentos indisponível.", response.status);
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "Verifique os dados da solicitação.";
    throw new ReceivablesRequestError(detail, response.status);
  }
  return data as T;
}
