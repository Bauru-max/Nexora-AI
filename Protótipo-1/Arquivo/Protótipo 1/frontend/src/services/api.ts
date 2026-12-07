export async function fetchNexoraApi(path: string): Promise<unknown> {
  const baseUrl = process.env.NEXORA_API_URL ?? "http://127.0.0.1:8000";

  try {
    const response = await fetch(new URL(path, baseUrl), {
      cache: "no-store",
      signal: AbortSignal.timeout(2500),
    });

    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
}
