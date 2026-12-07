"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  bucketLabels, confidenceLabels, evidenceLabels, formatDate, formatMoney, formatNumber,
  priorityLabels, ReceivablesRequestError, statusLabels, type Evidence, type Opportunity,
  type OpportunityStatus,
} from "../services/receivables";
import styles from "./receivables-workspace.module.css";

const auditDate = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo",
});

export function EvidenceList({ evidence }: { evidence: Evidence[] }) {
  if (!evidence.length) return <p className={styles.muted}>Nenhum registro de origem está disponível.</p>;

  return (
    <ul className={styles.evidenceList}>
      {evidence.map((item, index) => {
        const source = [item.filename, item.sheet && `aba ${item.sheet}`, item.line !== null && `linha ${item.line}`]
          .filter(Boolean).join(" · ");
        return (
          <li key={`${item.kind}-${item.record_id}-${item.line}-${index}`}>
            <div className={styles.evidenceHeading}>
              <strong>{evidenceLabels[item.kind] ?? item.kind}</strong>
              {item.amount_cents !== null && <strong>
                {item.currency && /^[A-Z]{3}$/.test(item.currency) ? formatMoney(item.amount_cents, item.currency)
                  : `${formatNumber.format(BigInt(item.amount_cents))} centavos`}
              </strong>}
            </div>
            <p>{source || "Arquivo de origem indisponível"}</p>
            {(item.transaction_date || item.reference) && <p>{[
              item.transaction_date && formatDate(item.transaction_date), item.reference,
            ].filter(Boolean).join(" · ")}</p>}
            {item.record_id && <small>Registro {item.record_id}</small>}
            {item.reversal_of_id && <small>Recebimento estornado {item.reversal_of_id}</small>}
          </li>
        );
      })}
    </ul>
  );
}

type DetailProps = {
  opportunity: Opportunity;
  onClose: () => void;
  onRefresh: () => Promise<boolean>;
  onSave: (opportunity: Opportunity, status: OpportunityStatus, note: string) => Promise<void>;
};

export function OpportunityDetail({ opportunity, onClose, onRefresh, onSave }: DetailProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [nextStatus, setNextStatus] = useState<OpportunityStatus | "">("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [conflict, setConflict] = useState(false);

  useEffect(() => {
    if (dialog.current && !dialog.current.open) dialog.current.showModal();
  }, []);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!nextStatus || !note.trim() || busy) return;
    setBusy(true);
    setMessage("");
    setError("");
    setConflict(false);
    try {
      await onSave(opportunity, nextStatus, note.trim());
      setNextStatus("");
      setNote("");
      setMessage("Status registrado no histórico de auditoria.");
    } catch (failure) {
      setConflict(failure instanceof ReceivablesRequestError && failure.status === 409);
      setError(failure instanceof Error ? failure.message : "Não foi possível atualizar o status.");
    } finally {
      setBusy(false);
    }
  }

  async function refresh() {
    setBusy(true);
    if (await onRefresh()) {
      setConflict(false);
      setError("");
      setNextStatus("");
    } else {
      setError("Não foi possível consultar o status atual.");
    }
    setBusy(false);
  }

  const { currency } = opportunity;
  const facts = [
    ["Valor original", formatMoney(opportunity.original_cents, currency)],
    ["Valor recebido", formatMoney(opportunity.received_cents, currency)],
    ["Saldo pendente", formatMoney(opportunity.pending_cents, currency)],
    ["Moeda", currency],
    ["Emissão", formatDate(opportunity.issued_on)],
    ["Vencimento", formatDate(opportunity.due_on)],
    ["Dias de atraso", formatNumber.format(opportunity.days_overdue)],
    ["Faixa", bucketLabels[opportunity.bucket]],
    ["Prioridade financeira", priorityLabels[opportunity.priority]],
    ["Confiabilidade dos dados", confidenceLabels[opportunity.confidence]],
    ...(opportunity.priority_basis ? [
      ["Faturas vencidas do cliente", formatNumber.format(opportunity.priority_basis.customer_overdue_count)],
      ["Concentração na moeda", `${formatNumber.format(opportunity.priority_basis.customer_concentration_percent)}%`],
    ] : []),
  ];

  return (
    <dialog className={styles.dialog} ref={dialog} aria-labelledby="receivable-detail-heading"
      onClose={onClose} onCancel={(event) => { if (busy) event.preventDefault(); }}>
      <div className={styles.dialogHeader}>
        <div>
          <p>{opportunity.customer}</p>
          <h3 id="receivable-detail-heading">{opportunity.document}</h3>
        </div>
        <button type="button" className={styles.secondary} disabled={busy} onClick={() => dialog.current?.close()}>Fechar</button>
      </div>
      <div className={styles.dialogContent}>
        <p className={styles.identifier}>Oportunidade {opportunity.id}</p>
        {!opportunity.active && <p className={styles.feedback}>Evidências da análise de {formatDate(opportunity.snapshot_on)}, quando a oportunidade estava ativa.</p>}
        <dl className={styles.facts}>
          {facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
        </dl>
        <section className={styles.detailSection}>
          <h4>Motivo da identificação</h4>
          <p>{opportunity.reason}</p>
          <h4>Recomendações de ação</h4>
          <ul className={styles.recommendations}>
            {opportunity.recommendations.map((recommendation) => <li key={recommendation}>{recommendation}</li>)}
          </ul>
        </section>
        <section className={styles.detailSection}>
          <h4>Registros financeiros e evidências</h4>
          <EvidenceList evidence={opportunity.evidence} />
        </section>
        <section className={styles.detailSection}>
          <h4>Status da oportunidade <span className={styles.statusBadge}>{statusLabels[opportunity.status]}</span></h4>
          {opportunity.persisted ? <>
            <p className={styles.muted}>O status acompanha a revisão da oportunidade. A recuperação financeira exige evidência de recebimento.</p>
            <form className={styles.statusForm} onSubmit={save}>
              <label>Novo status
                <select value={nextStatus} disabled={busy || conflict} required
                  onChange={(event) => setNextStatus(event.target.value as OpportunityStatus | "")}>
                  <option value="">Selecionar</option>
                  {Object.entries(statusLabels).filter(([status]) => status !== opportunity.status).map(([status, label]) => (
                    <option value={status} key={status} disabled={status === "confirmed" && !opportunity.active}>{label}</option>
                  ))}
                </select>
              </label>
              <label>Justificativa
                <textarea rows={2} maxLength={500} value={note} required disabled={busy || conflict}
                  onChange={(event) => setNote(event.target.value)} />
              </label>
              <div className={styles.actions}>
                <button type="submit" className={styles.primary} disabled={busy || conflict || !nextStatus || !note.trim()}>Salvar status</button>
                {conflict && <button type="button" className={styles.secondary} disabled={busy}
                  onClick={() => void refresh()}>Consultar status atual</button>}
              </div>
            </form>
          </> : <p className={styles.muted}>Registre a análise para gerenciar o status desta oportunidade.</p>}
          {message && <p role="status" className={styles.feedback}>{message}</p>}
          {busy && <p role="status" className={styles.muted}>Consultando o histórico…</p>}
          {error && <p role="alert" className={styles.error}>{error}</p>}
        </section>
        <section className={styles.detailSection}>
          <h4>Histórico de auditoria</h4>
          {opportunity.history.length ? <ol className={styles.history}>
            {opportunity.history.map((event) => <li key={event.version}>
              <strong>{event.prior_status && `${statusLabels[event.prior_status]} → `}{statusLabels[event.status]}</strong>
              <small>{auditDate.format(new Date(event.created_at))} · versão {event.version}</small>
              {event.note && <p>{event.note}</p>}
              {event.reference_date && <small>Data de referência {formatDate(event.reference_date)} · regras {event.rules_version}</small>}
            </li>)}
          </ol> : <p className={styles.muted}>Nenhuma mudança de status registrada.</p>}
        </section>
      </div>
    </dialog>
  );
}
