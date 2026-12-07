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
      <h2 id="status-heading" className="status-title">
        Status do sistema
      </h2>
      <p className="status-result" role="status">
        <span className="status-dot" data-state={state} aria-hidden="true" />
        {statusLabels[state]}
      </p>
      <p className="status-environment">
        Ambiente de desenvolvimento
      </p>
    </section>
  );
}

export async function SystemStatus() {
  const status = await getSystemStatus();
  return <StatusPanel state={status ? "operational" : "unavailable"} />;
}
