import { fetchNexoraApi } from "./api";

type SystemStatus = {
  status: "operational";
  product: "Nexora AI";
  module: "Nexora Discovery";
  version: string;
  environment: "development";
};

function isSystemStatus(value: unknown): value is SystemStatus {
  return (
    typeof value === "object" &&
    value !== null &&
    "status" in value &&
    value.status === "operational" &&
    "product" in value &&
    value.product === "Nexora AI" &&
    "module" in value &&
    value.module === "Nexora Discovery" &&
    "version" in value &&
    typeof value.version === "string" &&
    value.version.trim().length > 0 &&
    "environment" in value &&
    value.environment === "development"
  );
}

export async function getSystemStatus(): Promise<SystemStatus | null> {
  const value = await fetchNexoraApi("/api/v1/status");
  return isSystemStatus(value) ? value : null;
}
