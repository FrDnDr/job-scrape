import type { NextRequest } from "next/server";

export const runtime = "nodejs";

const publicPaths = new Map<string, string>([
  ["/health", "GET"],
  ["/sources", "GET"],
  ["/jobs", "GET"],
  ["/jobs/db", "GET"],
  ["/analytics", "GET"],
  ["/jobs/discover", "POST"],
  ["/resume/parse-text", "POST"],
  ["/resume/upload", "POST"],
  ["/match", "POST"],
  ["/match/summary", "POST"],
  ["/analytics/profile", "POST"],
]);

async function proxy(request: NextRequest) {
  const path = request.nextUrl.pathname.slice("/api".length);
  const method = publicPaths.get(path);
  if (!method) {
    return Response.json({ detail: "Not found." }, { status: 404 });
  }
  if (method !== request.method) {
    return Response.json({ detail: "Method not allowed." }, {
      status: 405,
      headers: { Allow: method },
    });
  }

  const origin = process.env.BACKEND_URL
    ?? process.env.API_PROXY_ORIGIN
    ?? "http://127.0.0.1:8000";
  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);

  try {
    const url = new URL(`${origin.replace(/\/$/, "")}${path}${request.nextUrl.search}`);
    const init = {
      method,
      headers,
      body: request.body,
      duplex: "half" as const,
      cache: "no-store" as const,
      redirect: "error" as const,
      signal: request.signal,
    };
    const upstream = await fetch(url, init);
    const responseHeaders = new Headers({ "cache-control": "no-store" });
    for (const name of ["content-type", "retry-after"]) {
      const value = upstream.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
  } catch {
    return Response.json({ detail: "Backend unreachable." }, { status: 502 });
  }
}

export { proxy as GET, proxy as POST };
