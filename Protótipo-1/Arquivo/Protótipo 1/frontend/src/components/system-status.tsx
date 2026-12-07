import { getSystemStatus } from "../services/status";

type StatusState = "loading" | "operational" | "unavailable";

const statusLabels: Record<StatusState, string> = {
  loading: "Verificando conexão…",
  operational: "Operacional",
  unavailable: "Backend indisponível",
};

export function StatusPanel({ state }: { state: StatusState }) {
  return (
    <section className="status-panel" aria-labelledby="status-heading">
      <h2 id="status-heading" className="text-sm font-medium text-muted">
        Status do sistema
      </h2>
      <p className="mt-3 flex items-center gap-3 text-xl font-semibold" role="status">
        <span className="status-dot" data-state={state} aria-hidden="true" />
        {statusLabels[state]}
      </p>
      <p className="mt-5 border-t border-white/10 pt-4 text-sm text-muted">
        Ambiente de desenvolvimento
      </p>
    </section>
  );
}

export async function SystemStatus() {
  const status = await getSystemStatus();
  return <StatusPanel state={status ? "operational" : "unavailable"} />;
}
