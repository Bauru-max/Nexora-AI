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
  const baseUrl = process.env.NEXORA_API_URL ?? "http://127.0.0.1:8000";

  try {
    const response = await fetch(new URL("/api/v1/status", baseUrl), {
      cache: "no-store",
      signal: AbortSignal.timeout(2500),
    });

    if (!response.ok) return null;

    const value: unknown = await response.json();
    return isSystemStatus(value) ? value : null;
  } catch {
    return null;
  }
}
