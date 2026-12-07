import { allowsBrowserMutation } from "../../../../services/browser-origin";

type Context = { params: Promise<{ parts?: string[] }> };

async function proxy(request: Request, context: Context) {
  const { parts = [] } = await context.params;
  const length = request.method === "POST" ? parts.length === 2 : parts.length <= 1;
  if (!length || parts.some((part) => !/^[0-9a-f-]{36}$/i.test(part))) {
    return Response.json({ detail: "Consulta inválida." }, { status: 400 });
  }
  if (request.method === "POST" && (!allowsBrowserMutation(request.headers) ||
       !request.headers.get("content-type")?.startsWith("application/json"))) {
    return Response.json({ detail: "Origem da revisão inválida." }, { status: 403 });
  }
  try {
    const base = process.env.NEXORA_API_URL ?? "http://127.0.0.1:8000";
    const suffix = parts.length ? "/" + parts.join("/") : "";
    const body = request.method === "POST" ? await request.text() : undefined;
    if (body && body.length > 4096) return Response.json({ detail: "Revisão excede o limite." }, { status: 413 });
    const response = await fetch(new URL("/api/v1/internal/quality" + suffix, base), {
      method: request.method, cache: "no-store", signal: AbortSignal.timeout(5000),
      body, headers: body ? { "Content-Type": "application/json" } : undefined,
    });
    return new Response(response.body, { status: response.status, headers: { "Content-Type": "application/json" } });
  } catch {
    return Response.json({ detail: "Central de qualidade indisponível." }, { status: 503 });
  }
}

export const GET = proxy;
export const POST = proxy;
