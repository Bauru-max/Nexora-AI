/** Check the browser's origin against the exact allowed local request host. */
export function allowsBrowserMutation(headers: Headers, port = process.env.NEXORA_FRONTEND_PORT ?? "3001"): boolean {
  if (!/^[1-9][0-9]{0,4}$/.test(port) || Number(port) > 65535) return false;

  const host = headers.get("host");
  if (host !== `127.0.0.1:${port}` && host !== `localhost:${port}`) return false;
  const expected = `http://${host}`;
  const fetchSite = headers.get("sec-fetch-site");
  if (fetchSite !== null && fetchSite !== "same-origin") return false;

  const origin = headers.get("origin");
  if (origin !== null) return origin === expected;

  const referer = headers.get("referer");
  if (!referer) return false;
  try {
    const url = new URL(referer);
    return !url.username && !url.password && url.origin === expected;
  } catch {
    return false;
  }
}
