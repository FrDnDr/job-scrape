import type { NextRequest } from "next/server";
import { neonAuth } from "../../../../lib/neon-auth";

type Context = { params: Promise<{ path: string[] }> };

async function handle(request: NextRequest, context: Context) {
  const handler = neonAuth()?.handler();
  if (!handler) return Response.json({ error: "Account service unavailable." }, { status: 503 });
  return handler[request.method as "GET" | "POST"](request, context);
}

export { handle as GET, handle as POST };
