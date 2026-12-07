import { allowsBrowserMutation } from "../../../../services/browser-origin";

type Context = { params: Promise<{ action: string }> };

async function proxy(request: Request, context: Context) {
  const { action } = await context.params;
  const method = request.method;
  if (!(method === "GET" ? action === "history" : ["preview", "confirm"].includes(action))) {
    return Response.json({ detail: "Operação indisponível." }, { status: 404 });
  }
  if (method === "POST" && !allowsBrowserMutation(request.headers)) {
    return Response.json({ detail: "Origem do envio inválida." }, { status: 403 });
  }
  const suffix = action === "history" ? "" : "/" + action;
  const base = process.env.NEXORA_API_URL ?? "http://127.0.0.1:8000";
  try {
    const upstream = new URL("/api/v1/internal/import-files" + suffix, base);
    upstream.search = new URL(request.url).search;
    const init: RequestInit & { duplex?: "half" } = { method, cache: "no-store", signal: AbortSignal.timeout(30000) };
    if (method === "POST") {
      init.body = request.body;
      init.duplex = "half";
    }
    const response = await fetch(upstream, init);
    return new Response(response.body, { status: response.status, headers: { "Content-Type": "application/json" } });
  } catch {
    return Response.json({ detail: "Serviço de importação indisponível. Tente novamente." }, { status: 503 });
  }
}

export const GET = proxy;
export const POST = proxy;
