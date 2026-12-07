import { allowsBrowserMutation } from "../../../../services/browser-origin";

type Context = { params: Promise<{ parts?: string[] }> };

const maximumBodyBytes = 4096;
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const responseHeaders = { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" };

function fail(detail: string, status: number) {
  return Response.json({ detail }, { status, headers: responseHeaders });
}

async function readJson(request: Request): Promise<string | Response> {
  if (!/^application\/json(?:\s*;\s*charset=(?:utf-8|"utf-8"))?$/i.test(request.headers.get("content-type") ?? "")) {
    return fail("Envie a solicitação no formato JSON.", 415);
  }
  if (Number(request.headers.get("content-length")) > maximumBodyBytes) {
    return fail("A solicitação excede o limite permitido.", 413);
  }
  const reader = request.body?.getReader();
  if (!reader) return fail("Envie um objeto JSON válido.", 400);

  const decoder = new TextDecoder("utf-8", { fatal: true });
  let length = 0;
  let content = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      length += value.byteLength;
      if (length > maximumBodyBytes) {
        void reader.cancel().catch(() => undefined);
        return fail("A solicitação excede o limite permitido.", 413);
      }
      content += decoder.decode(value, { stream: true });
    }
    const data: unknown = JSON.parse(content + decoder.decode());
    if (data === null || typeof data !== "object" || Array.isArray(data)) {
      return fail("Envie um objeto JSON válido.", 400);
    }
    return JSON.stringify(data);
  } catch {
    return fail("Envie um objeto JSON válido.", 400);
  } finally {
    reader.releaseLock();
  }
}

async function proxy(request: Request, context: Context) {
  const { parts = [] } = await context.params;
  const [action, field] = parts;
  const mutation = request.method === "POST";
  const run = mutation && parts.length === 1 && action === "run";
  const update = mutation && parts.length === 2 && uuid.test(action) && field === "status";
  if (mutation ? !run && !update : parts.length !== 0) return fail("Consulta inválida.", 404);

  if (mutation) {
    if (!allowsBrowserMutation(request.headers)) return fail("Origem da solicitação inválida.", 403);
  } else {
    const port = process.env.NEXORA_FRONTEND_PORT ?? "3001";
    const host = request.headers.get("host");
    if (host !== `127.0.0.1:${port}` && host !== `localhost:${port}`) {
      return fail("Endereço da solicitação inválido.", 403);
    }
  }

  const search = new URL(request.url).searchParams;
  const dates = search.getAll("reference_date");
  if (Array.from(search.keys()).some((name) => name !== "reference_date")
      || dates.length > 1 || (update && dates.length > 0)
      || (dates.length && !/^\d{4}-\d{2}-\d{2}$/.test(dates[0]))) {
    return fail("Data de referência inválida.", 400);
  }

  let body: string | undefined;
  if (mutation) {
    const payload = await readJson(request);
    if (payload instanceof Response) return payload;
    if (run && payload !== "{}") return fail("Use a data de referência na consulta da análise.", 400);
    body = payload;
  }

  try {
    const base = process.env.NEXORA_API_URL ?? "http://127.0.0.1:8000";
    const path = run ? "/run" : update ? `/${action}/status` : "";
    const url = new URL("/api/v1/internal/receivables" + path, base);
    if (dates.length) url.searchParams.set("reference_date", dates[0]);
    const response = await fetch(url, {
      method: request.method, body, headers: body ? { "Content-Type": "application/json" } : undefined,
      cache: "no-store", redirect: "error", signal: AbortSignal.timeout(20_000),
    });
    if (!response.headers.get("content-type")?.startsWith("application/json")) {
      return fail("Central de recebimentos indisponível.", 503);
    }
    return new Response(response.body, {
      status: response.status, headers: { ...responseHeaders, "Content-Type": "application/json" },
    });
  } catch {
    return fail("Central de recebimentos indisponível.", 503);
  }
}

export const GET = proxy;
export const POST = proxy;
