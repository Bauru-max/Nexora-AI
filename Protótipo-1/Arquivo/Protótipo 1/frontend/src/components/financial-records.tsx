"use client";

import { useState } from "react";

import type { ReceiptKind } from "../services/demo";
import styles from "./dashboard.module.css";

type PaginationProps = {
  page: number;
  pageCount: number;
  onPageChange: (page: number) => void;
  label: string;
};

export type InvoiceRow = {
  id: string;
  number: string;
  counterparty: string;
  direction: "payable" | "receivable";
  dueOn: string | null;
  amountCents: string;
  currency: string;
  sourceReference: string;
};

export type MovementRow = {
  id: string;
  kind: "payment" | ReceiptKind;
  invoiceNumber: string;
  bookedOn: string;
  amountCents: string;
  currency: string;
  sourceReference: string;
};

const dateFormat = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeZone: "UTC" });
const movementLabels: Record<MovementRow["kind"], string> = {
  payment: "Pagamento",
  receipt: "Recebimento",
  reversal: "Estorno de recebimento",
  credit_adjustment: "Ajuste credor",
  debit_adjustment: "Ajuste devedor",
};

function formatDate(isoDate: string | null) {
  return isoDate ? dateFormat.format(new Date(isoDate)) : "Sem data";
}

function formatAmount(cents: string, currency: string) {
  const amount = BigInt(cents);
  const divisor = BigInt(100);
  const fraction = String(amount % divisor).padStart(2, "0");
  const format = new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  return format.formatToParts(amount / divisor)
    .map((part) => part.type === "fraction" ? fraction : part.value)
    .join("");
}

function Pagination({ page, pageCount, onPageChange, label }: PaginationProps) {
  if (pageCount <= 1) return null;

  return (
    <nav className={styles.pagination} aria-label={label}>
      <button type="button" disabled={page === 0} onClick={() => onPageChange(page - 1)}>Anterior</button>
      <span aria-live="polite">{page + 1} de {pageCount}</span>
      <button type="button" disabled={page + 1 >= pageCount} onClick={() => onPageChange(page + 1)}>Próxima</button>
    </nav>
  );
}

export function InvoiceTable({ invoices }: { invoices: InvoiceRow[] }) {
  const [direction, setDirection] = useState("all");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);
  const pageSize = 10;
  const needle = query.trim().toLocaleLowerCase("pt-BR");
  const filtered = invoices.filter((invoice) =>
    (direction === "all" || invoice.direction === direction) &&
    [invoice.number, invoice.counterparty].some((value) => value.toLocaleLowerCase("pt-BR").includes(needle)),
  );
  const visible = filtered.slice(page * pageSize, (page + 1) * pageSize);

  return (
    <section className={styles.panel} aria-labelledby="invoice-heading">
      <div className={styles.panelHeader}>
        <h3 id="invoice-heading">Faturas</h3>
        <div className={styles.filters}>
          <input
            type="search"
            aria-label="Buscar por fatura ou contraparte"
            placeholder="Buscar fatura"
            value={query}
            onChange={(event) => { setQuery(event.target.value); setPage(0); }}
          />
          <select
            aria-label="Filtrar por tipo de fatura"
            value={direction}
            onChange={(event) => { setDirection(event.target.value); setPage(0); }}
          >
            <option value="all">Todos os tipos</option>
            <option value="payable">A pagar</option>
            <option value="receivable">A receber</option>
          </select>
        </div>
      </div>
      {visible.length ? (
        <div className={styles.tableScroll} tabIndex={0} role="region" aria-label="Tabela de faturas">
          <table className={styles.table}>
            <thead>
              <tr>
                <th scope="col">Fatura / Contraparte</th>
                <th scope="col">Tipo</th>
                <th scope="col">Vencimento</th>
                <th scope="col">Valor</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((invoice) => (
                <tr key={invoice.id}>
                  <th scope="row">
                    <details className={styles.recordDetails}>
                      <summary>{invoice.number}</summary>
                      <small>Origem: {invoice.sourceReference}</small>
                    </details>
                    <span className={styles.counterparty}>{invoice.counterparty}</span>
                  </th>
                  <td><span className={styles.direction} data-direction={invoice.direction}>
                    {invoice.direction === "payable" ? "A pagar" : "A receber"}
                  </span></td>
                  <td>{formatDate(invoice.dueOn)}</td>
                  <td className={styles.amount}>{formatAmount(invoice.amountCents, invoice.currency)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : <p className={styles.empty}>Nenhuma fatura corresponde à consulta.</p>}
      <Pagination page={page} pageCount={Math.ceil(filtered.length / pageSize)} onPageChange={setPage} label="Páginas de faturas" />
    </section>
  );
}

export function MovementsList({ movements }: { movements: MovementRow[] }) {
  const [kind, setKind] = useState("all");
  const [page, setPage] = useState(0);
  const pageSize = 6;
  const filtered = movements.filter((movement) => kind === "all" || movement.kind === kind);
  const visible = filtered.slice(page * pageSize, (page + 1) * pageSize);

  return (
    <section className={styles.panel} aria-labelledby="movement-heading">
      <div className={styles.panelHeader}>
        <h3 id="movement-heading">Movimentações</h3>
        <div className={styles.filters}>
          <select
            aria-label="Filtrar por tipo de movimentação"
            value={kind}
            onChange={(event) => { setKind(event.target.value); setPage(0); }}
          >
            <option value="all">Todas</option>
            <option value="payment">Pagamentos</option>
            <option value="receipt">Recebimentos</option>
            <option value="reversal">Estornos</option>
            <option value="credit_adjustment">Ajustes credores</option>
            <option value="debit_adjustment">Ajustes devedores</option>
          </select>
        </div>
      </div>
      {visible.length ? (
        <ul className={styles.movementList}>
          {visible.map((movement) => (
            <li key={`${movement.kind}-${movement.id}`}>
              <span className={styles.movementIcon} data-kind={movement.kind} aria-hidden="true">
                {movement.kind === "payment" ? "↗" : "↙"}
              </span>
              <div className={styles.movementBody}>
                <strong>{movementLabels[movement.kind]}</strong>
                <details className={styles.recordDetails}>
                  <summary>{movement.invoiceNumber} · {formatDate(movement.bookedOn)}</summary>
                  <small>Origem: {movement.sourceReference}</small>
                </details>
              </div>
              <span className={styles.amount}>{formatAmount(movement.amountCents, movement.currency)}</span>
            </li>
          ))}
        </ul>
      ) : <p className={styles.empty}>Nenhuma movimentação corresponde à consulta.</p>}
      <Pagination page={page} pageCount={Math.ceil(filtered.length / pageSize)} onPageChange={setPage} label="Páginas de movimentações" />
    </section>
  );
}
