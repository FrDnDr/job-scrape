import { createRealtime, rawSql } from "@neon/realtime/server";
import { neonAuth } from "../../../lib/neon-auth";

type WarehouseRow = { id: number; total: number };

export async function GET() {
  const auth = neonAuth();
  if (!auth || !(await auth.getSession()).data?.user) {
    return Response.json({ error: "Sign in to see warehouse activity." }, { status: 401 });
  }

  const { DATABASE_URL, NEON_BRANCH_ID, NEON_FUNCTION_HOST_SUFFIX, WAREHOUSE_FUNCTION_SECRET,
    NEON_REALTIME_URL, NEON_REALTIME_SECRET } = process.env;
  if (!DATABASE_URL || !NEON_BRANCH_ID || !NEON_FUNCTION_HOST_SUFFIX || !WAREHOUSE_FUNCTION_SECRET ||
      !NEON_REALTIME_URL || !NEON_REALTIME_SECRET) {
    return Response.json({ error: "Warehouse activity unavailable." }, { status: 503 });
  }

  try {
    const host = NEON_FUNCTION_HOST_SUFFIX.replace(/^\./, "");
    const stats = await fetch(`https://${NEON_BRANCH_ID}-hello.${host}/`, {
      headers: { "x-secret": WAREHOUSE_FUNCTION_SECRET },
      redirect: "error",
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    if (!stats.ok) throw new Error("Warehouse function unavailable");

    const realtime = createRealtime({
      secret: NEON_REALTIME_SECRET,
      db: new URL(DATABASE_URL).pathname.slice(1),
    });
    const query = await realtime.seal({
      query: rawSql<WarehouseRow>("SELECT 1::integer AS id, count(*)::integer AS total FROM public.fact_job_posting"),
    });
    const { total } = await stats.json();
    return Response.json({ total, query, url: NEON_REALTIME_URL }, {
      headers: { "Cache-Control": "private, no-store" },
    });
  } catch {
    return Response.json({ error: "Warehouse activity unavailable." }, { status: 503 });
  }
}
