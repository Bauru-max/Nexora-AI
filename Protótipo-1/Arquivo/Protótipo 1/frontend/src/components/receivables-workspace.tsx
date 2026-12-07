"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  bucketLabels, confidenceLabels, formatDate, formatMoney, formatNumber, formatPercent, parseAmount,
  priorityLabels, requestReceivables, searchKey, statusLabels, type Bucket, type CurrencyReport,
  type Opportunity, type OpportunityStatus, type Report, type Review, type Workflow,
} from "../services/receivables";
import { EvidenceList, OpportunityDetail } from "./receivables-detail";
import styles from "./receivables-workspace.module.css";

const initialFilters = { search: "", currency: "", bucket: "", status: "", minimum: "", maximum: "", customer: "" };
const pageSize = 10;
const zero = BigInt(0);

function Bar({ value, maximum }: { value: string; maximum: string }) {
  const limit = BigInt(maximum);
  const cents = BigInt(value);
  const width = limit > zero && cents > zero ? Math.max(1, Number(cents * BigInt(10_000) / limit) / 100) : 0;
  return <span className={styles.barTrack} aria-hidden="true"><span style={{ width: `${width}%` }} /></span>;
}

function CurrencyDashboard({ data, bucket, customer, selectBucket, selectCustomer }: {
  data: CurrencyReport;
  bucket: string;
  customer: string;
  selectBucket: (value: Bucket) => void;
  selectCustomer: (value: string) => void;
}) {
  const { currency } = data;
  const metrics = [
    ["Valor analisado", formatMoney(data.analyzed_cents, currency)],
    ["Valor recebido", formatMoney(data.received_cents, currency)],
    ["Valor pendente", formatMoney(data.pending_cents, currency)],
    ["Valor vencido", formatMoney(data.overdue_cents, currency)],
    ["Valor a vencer", formatMoney(data.future_cents, currency)],
    ["Vence hoje", formatMoney(data.due_today_cents, currency)],
    ["Faturas vencidas", formatNumber.format(data.overdue_count)],
    ["Clientes com pendências", formatNumber.format(data.pending_customer_count)],
    ["Índice de inadimplência", formatPercent(data.delinquency_rate_percent)],
    ["Atraso médio", data.average_days_overdue === null ? "—" : `${formatNumber.format(data.average_days_overdue)} dias`],
  ];
  const highestAging = data.aging.reduce((maximum, item) =>
    BigInt(item.pending_cents) > BigInt(maximum) ? item.pending_cents : maximum, "0");
  const highestCustomer = data.ranking.reduce((maximum, item) =>
    BigInt(item.pending_cents) > BigInt(maximum) ? item.pending_cents : maximum, "0");

  return (
    <>
      <dl className={styles.metricGrid} aria-label={`Indicadores em ${currency}`}>
        {metrics.map(([label, value]) => <div key={label} data-accent={label === "Valor vencido" ? "overdue" : undefined}>
          <dt>{label}</dt><dd>{value}</dd>
        </div>)}
      </dl>
      <details className={styles.methodology}>
        <summary>Como os indicadores são calculados</summary>
        <p>O índice divide o saldo vencido pelo principal ajustado das faturas avaliáveis na moeda, incluindo as pagas. A base em {currency} é {formatMoney(data.eligible_principal_cents, currency)}.</p>
        <p>O atraso médio usa os dias corridos das faturas vencidas, com o mesmo peso para cada fatura. A concentração divide o saldo de cada cliente pelo saldo pendente da moeda.</p>
        <p>O saldo a vencer começa após a data de referência. Os vencimentos nessa data aparecem em “Vence hoje”.</p>
      </details>
      <div className={styles.charts}>
        <section className={styles.panel} aria-labelledby="receivables-aging-heading">
          <h3 id="receivables-aging-heading">Envelhecimento da dívida</h3>
          <ul className={styles.chartList}>
            {data.aging.map((entry) => {
              const breakdown = <>
                <span className={styles.chartLabel}>{bucketLabels[entry.bucket]}<small>{formatNumber.format(entry.invoice_count)} {entry.invoice_count === 1 ? "fatura" : "faturas"}</small></span>
                <Bar value={entry.pending_cents} maximum={highestAging} />
                <strong>{formatMoney(entry.pending_cents, currency)}</strong>
              </>;
              return <li key={entry.bucket}>
                {entry.bucket === "future" || entry.bucket === "due_today" || !entry.invoice_count
                  ? <div className={styles.chartRow}>{breakdown}</div>
                  : <button type="button" className={styles.chartRow}
                      aria-pressed={bucket === entry.bucket} onClick={() => selectBucket(entry.bucket)}>{breakdown}</button>}
              </li>;
            })}
          </ul>
        </section>
        <section className={styles.panel} aria-labelledby="receivables-ranking-heading">
          <h3 id="receivables-ranking-heading">Clientes por saldo pendente</h3>
          {data.ranking.length ? <ol className={styles.chartList + " " + styles.ranking}>
            {data.ranking.map((entry) => {
              const breakdown = <>
                <span className={styles.chartLabel}>{entry.customer}<small>
                  {formatPercent(entry.concentration_percent)} do pendente · {formatNumber.format(entry.overdue_count)} {entry.overdue_count === 1 ? "vencida" : "vencidas"}
                </small></span>
                <Bar value={entry.pending_cents} maximum={highestCustomer} />
                <strong>{formatMoney(entry.pending_cents, currency)}</strong>
              </>;
              return <li key={entry.customer_id}>{entry.overdue_count
                ? <button type="button" className={styles.chartRow} aria-pressed={customer === entry.customer_id}
                    onClick={() => selectCustomer(entry.customer_id)}>{breakdown}</button>
                : <div className={styles.chartRow}>{breakdown}</div>}
              </li>;
            })}
          </ol> : <p className={styles.empty}>Nenhum cliente com saldo pendente em {currency}.</p>}
        </section>
      </div>
    </>
  );
}

function Pagination({ page, totalPages, onPage }: { page: number; totalPages: number; onPage: (page: number) => void }) {
  if (totalPages <= 1) return null;
  return <div className={styles.pagination}>
    <button type="button" className={styles.secondary} disabled={page <= 1} onClick={() => onPage(page - 1)}>Anterior</button>
    <span>Página {page} de {totalPages}</span>
    <button type="button" className={styles.secondary} disabled={page >= totalPages} onClick={() => onPage(page + 1)}>Próxima</button>
  </div>;
}

function OpportunitiesTable({ opportunities, page, onPage, onSelect, label }: {
  opportunities: Opportunity[];
  page: number;
  onPage: (page: number) => void;
  onSelect: (id: string) => void;
  label: string;
}) {
  const totalPages = Math.ceil(opportunities.length / pageSize);
  const currentPage = Math.min(page, Math.max(1, totalPages));
  const rows = opportunities.slice((currentPage - 1) * pageSize, currentPage * pageSize);
  return (
    <>
      <div className={styles.tableScroll} tabIndex={0} role="region" aria-label={label}>
        <table className={styles.table}>
          <thead><tr>
            <th scope="col">Documento e cliente</th><th scope="col">Saldo pendente</th><th scope="col">Atraso</th>
            <th scope="col">Prioridade</th><th scope="col">Confiabilidade</th><th scope="col">Status</th>
          </tr></thead>
          <tbody>{rows.map((item) => (
            <tr key={item.id}>
              <th scope="row"><button type="button" className={styles.document}
                onClick={() => onSelect(item.id)} aria-label={`Abrir oportunidade ${item.document} de ${item.customer}`}>{item.document}</button>
                <small>{item.customer}</small>
              </th>
              <td>{formatMoney(item.pending_cents, item.currency)} <small>{item.currency}</small></td>
              <td>{formatNumber.format(item.days_overdue)} dias</td>
              <td><span data-priority={item.priority} className={styles.priorityBadge}>{priorityLabels[item.priority]}</span></td>
              <td>{confidenceLabels[item.confidence]}</td>
              <td><span className={styles.statusBadge}>{statusLabels[item.status]}</span>{!item.persisted && <small>Em prévia</small>}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      <Pagination page={currentPage} totalPages={totalPages} onPage={onPage} />
    </>
  );
}

function Reviews({ reviews }: { reviews: Review[] }) {
  const [page, setPage] = useState(1);
  const totalPages = Math.ceil(reviews.length / pageSize);
  const currentPage = Math.min(page, Math.max(1, totalPages));
  return (
    <section className={styles.panel} aria-labelledby="receivables-reviews-heading">
      <div className={styles.panelHeader}>
        <div>
          <h3 id="receivables-reviews-heading">Registros para revisão</h3>
          <p>Registros com dados insuficientes ou divergências que exigem conferência.</p>
        </div>
        <span className={styles.count}>{formatNumber.format(reviews.length)}</span>
      </div>
      {reviews.length ? <>
        <ul className={styles.reviews}>
          {reviews.slice((currentPage - 1) * pageSize, currentPage * pageSize).map((item, index) => (
            <li key={`${item.invoice_id}-${item.document}-${currentPage}-${index}`}>
              <details>
                <summary>
                  <strong>{item.document ?? item.customer ?? "Documento sem vínculo identificado"}</strong>
                  {item.document && item.customer && <span>{item.customer}</span>}
                  {item.currency && <small>{item.currency}</small>}
                </summary>
                <p>{item.reason}</p>
                <EvidenceList evidence={item.evidence} />
                {item.quality_run_id && <p><a href="#qualidade">Consultar Qualidade de Dados</a> · lote {item.quality_run_id}</p>}
              </details>
            </li>
          ))}
        </ul>
        <Pagination page={currentPage} totalPages={totalPages} onPage={setPage} />
      </> : <p className={styles.empty}>Nenhum registro requer revisão nesta data.</p>}
    </section>
  );
}

export function ReceivablesWorkspace() {
  const [report, setReport] = useState<Report>();
  const [date, setDate] = useState("");
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [filters, setFilters] = useState(initialFilters);
  const [viewCurrency, setViewCurrency] = useState("");
  const [selected, setSelected] = useState("");
  const [page, setPage] = useState(1);
  const [historyPage, setHistoryPage] = useState(1);
  const reportDate = useRef("");
  const controller = useRef<AbortController | null>(null);
  const mutating = useRef(false);

  const load = useCallback(async (reference: string, persist = false) => {
    if (mutating.current) return false;
    mutating.current = persist;
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    setLoading(true);
    setError("");
    setNotice("");

    try {
      const query = reference ? "?" + new URLSearchParams({ reference_date: reference }) : "";
      const payload = await requestReceivables<Report>((persist ? "/run" : "") + query, {
        ...(persist && { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }),
        signal: current.signal,
      });
      if (current.signal.aborted) return false;
      reportDate.current = payload.reference_date;
      setReport(payload);
      setDate((draft) => draft === reference ? payload.reference_date : draft);
      if (persist) setNotice("Análise registrada e oportunidades atualizadas.");
      return true;
    } catch (failure) {
      if (!current.signal.aborted) {
        setError(failure instanceof Error ? failure.message : "Não foi possível carregar a análise de recebimentos.");
      }
      return false;
    } finally {
      if (!current.signal.aborted) setLoading(false);
      if (persist) mutating.current = false;
    }
  }, []);

  useEffect(() => {
    const refresh = () => { void load(reportDate.current); };
    refresh();
    window.addEventListener("nexora-quality-updated", refresh);
    return () => {
      window.removeEventListener("nexora-quality-updated", refresh);
      controller.current?.abort();
    };
  }, [load]);

  async function saveStatus(opportunity: Opportunity, status: OpportunityStatus, note: string) {
    if (mutating.current) throw new Error("Aguarde a análise atual terminar.");
    mutating.current = true;
    controller.current?.abort();
    setLoading(false);
    try {
      const update = await requestReceivables<Workflow>(`/${opportunity.id}/status`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status, note, expected_version: opportunity.version }),
      });
      const replace = (item: Opportunity) => item.id === opportunity.id ? { ...item, ...update } : item;
      setReport((current) => current && ({
        ...current, opportunities: current.opportunities.map(replace),
        inactive_opportunities: current.inactive_opportunities?.map(replace),
      }));
    } finally {
      mutating.current = false;
    }
  }

  function changeFilters(patch: Partial<typeof initialFilters>) {
    setFilters((current) => ({ ...current, ...patch }));
    setPage(1);
  }

  const currencyReport = report?.currencies.find((item) => item.currency === viewCurrency) ?? report?.currencies[0];
  const historical = report?.inactive_opportunities ?? [];
  const opportunity = report?.opportunities.find((item) => item.id === selected) ?? historical.find((item) => item.id === selected);
  const currencyOptions = [...new Set([
    ...(report?.currencies.map((item) => item.currency) ?? []),
    ...(report?.opportunities.map((item) => item.currency) ?? []),
  ])].sort();
  const customerName = currencyReport?.ranking.find((item) => item.customer_id === filters.customer)?.customer ?? filters.customer;
  const minimum = parseAmount(filters.minimum);
  const maximum = parseAmount(filters.maximum);
  const invalidMinimum = Boolean(filters.minimum.trim()) && minimum === null;
  const invalidMaximum = Boolean(filters.maximum.trim()) && maximum === null;
  const invalidRange = minimum !== null && maximum !== null && minimum > maximum;
  const query = searchKey(filters.search);
  const filtered = report?.opportunities.filter((item) =>
    (!filters.currency || item.currency === filters.currency) &&
    (!filters.bucket || item.bucket === filters.bucket) &&
    (!filters.status || item.status === filters.status) &&
    (!filters.customer || item.customer_id === filters.customer) &&
    (minimum === null || BigInt(item.pending_cents) >= minimum) &&
    (maximum === null || BigInt(item.pending_cents) <= maximum) &&
    (!query || [item.document, item.customer].some((value) => searchKey(value).includes(query)))) ?? [];

  return (
    <section id="recebimentos-vencidos" className={styles.workspace} aria-labelledby="receivables-heading">
      <header className={styles.header}>
        <div>
          <h2 id="receivables-heading">Recebimentos Vencidos</h2>
          <p>Acompanhe saldos em atraso, evidências e oportunidades de recuperação.</p>
        </div>
        <form className={styles.referenceForm} onSubmit={(event) => { event.preventDefault(); void load(date); }}>
          <label>Data de referência <input type="date" value={date} onChange={(event) => setDate(event.target.value)} disabled={loading} /></label>
          <div className={styles.actions}>
            <button type="submit" className={styles.secondary} disabled={loading}>Consultar</button>
            <button type="button" className={styles.primary} disabled={loading}
              onClick={() => void load(date, true)}>Registrar análise</button>
          </div>
        </form>
      </header>
      {loading && <p className={styles.feedback} role="status" data-state="loading">Processando a análise de recebimentos…</p>}
      {error && <p className={styles.error} role="alert">{error}{report && " A análise anterior continua disponível."}</p>}
      {notice && <p className={styles.feedback} role="status">{notice}</p>}
      {report && <div className={styles.body} aria-busy={loading}>
        <div className={styles.reportMeta}>
          <p>Posição em <strong>{formatDate(report.reference_date)}</strong> <span>· Regras {report.rules_version}</span></p>
          {report.currencies.length > 0 && <div className={styles.currencyTabs} role="group" aria-label="Moeda dos indicadores">
            {report.currencies.map(({ currency }) => <button key={currency} type="button" className={styles.secondary}
              aria-pressed={currencyReport?.currency === currency} onClick={() => {
                setViewCurrency(currency);
                changeFilters({ currency, bucket: "", customer: "" });
              }}>{currency}</button>)}
          </div>}
        </div>
        {currencyReport ? <CurrencyDashboard data={currencyReport}
          bucket={filters.currency === currencyReport.currency ? filters.bucket : ""}
          customer={filters.currency === currencyReport.currency ? filters.customer : ""}
          selectBucket={(bucket) => changeFilters({ currency: currencyReport.currency, bucket: filters.bucket === bucket ? "" : bucket })}
          selectCustomer={(customer) => changeFilters({ currency: currencyReport.currency, customer: filters.customer === customer ? "" : customer })} />
          : <p className={styles.empty}>Ainda não há faturas de recebimento disponíveis nesta data. Confirme um arquivo sintético em Importações para iniciar.</p>}

        <section className={styles.panel} aria-labelledby="receivables-opportunities-heading">
          <div className={styles.panelHeader}>
            <div>
              <h3 id="receivables-opportunities-heading">Oportunidades financeiras</h3>
              <p>Faturas vencidas com saldo pendente sustentado por evidências.</p>
            </div>
            <span className={styles.count}>{formatNumber.format(report.opportunities.length)}</span>
          </div>
          <div className={styles.filters}>
            <label>Cliente ou documento
              <input type="search" value={filters.search} onChange={(event) => changeFilters({ search: event.target.value })} />
            </label>
            <label>Moeda
              <select value={filters.currency} onChange={(event) => changeFilters({ currency: event.target.value, customer: "" })}>
                <option value="">Todas</option>{currencyOptions.map((option) => <option key={option}>{option}</option>)}
              </select>
            </label>
            <label>Faixa de atraso
              <select value={filters.bucket} onChange={(event) => changeFilters({ bucket: event.target.value })}>
                <option value="">Todas</option>
                {Object.entries(bucketLabels).filter(([key]) => key.startsWith("overdue")).map(([key, label]) =>
                  <option value={key} key={key}>{label}</option>)}
              </select>
            </label>
            <label>Status
              <select value={filters.status} onChange={(event) => changeFilters({ status: event.target.value })}>
                <option value="">Todos</option>{Object.entries(statusLabels).map(([key, label]) =>
                  <option value={key} key={key}>{label}</option>)}
              </select>
            </label>
            <label>Saldo mínimo
              <input inputMode="decimal" placeholder="0,00" aria-invalid={invalidMinimum || invalidRange}
                value={filters.minimum} onChange={(event) => changeFilters({ minimum: event.target.value })} />
            </label>
            <label>Saldo máximo
              <input inputMode="decimal" placeholder="Sem limite" aria-invalid={invalidMaximum || invalidRange}
                value={filters.maximum} onChange={(event) => changeFilters({ maximum: event.target.value })} />
            </label>
          </div>
          <div className={styles.filterSummary}>
            <p aria-live="polite">{formatNumber.format(filtered.length)} de {formatNumber.format(report.opportunities.length)} oportunidades</p>
            {filters.customer && <button type="button" className={styles.secondary}
              onClick={() => changeFilters({ customer: "" })}>{customerName} <span aria-hidden="true">×</span></button>}
            {Object.values(filters).some(Boolean) && <button type="button" className={styles.textButton}
              onClick={() => changeFilters(initialFilters)}>Limpar filtros</button>}
          </div>
          {invalidMinimum || invalidMaximum || invalidRange ? <p className={styles.error} role="alert">
            {invalidRange ? "O saldo máximo deve ser igual ou maior que o mínimo." : "Use um valor positivo ou zero, com até duas casas decimais."}
          </p> : filtered.length ? <OpportunitiesTable opportunities={filtered} page={page} onPage={setPage}
            onSelect={setSelected} label="Oportunidades financeiras" /> : <p className={styles.empty}>
            {report.opportunities.length ? "Nenhuma oportunidade corresponde aos filtros." : "Nenhuma oportunidade identificada nesta data."}
          </p>}
        </section>
        <Reviews reviews={report.reviews} />
        {historical.length > 0 && <details className={styles.panel + " " + styles.historical}>
          <summary>Oportunidades fora da análise atual ({formatNumber.format(historical.length)})</summary>
          <OpportunitiesTable opportunities={historical} page={historyPage} onPage={setHistoryPage}
            onSelect={setSelected} label="Oportunidades fora da análise atual" />
        </details>}
      </div>}
      {opportunity && <OpportunityDetail key={opportunity.id} opportunity={opportunity}
        onClose={() => setSelected("")} onRefresh={() => load(reportDate.current)} onSave={saveStatus} />}
    </section>
  );
}
