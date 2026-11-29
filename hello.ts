import { timingSafeEqual } from "node:crypto";
import { attachDatabasePool } from "@neon/functions";
import { Pool } from "pg";

const pool = new Pool({ connectionString: process.env.DATABASE_URL, max: 2 });
attachDatabasePool(pool);

export default async function warehouse(request: Request): Promise<Response> {
  const expected = Buffer.from(process.env.WAREHOUSE_FUNCTION_SECRET ?? "");
  const provided = Buffer.from(request.headers.get("x-secret") ?? "");
  if (!expected.length || provided.length !== expected.length || !timingSafeEqual(provided, expected)) {
    return new Response(null, { status: 401 });
  }
  if (request.method !== "GET") {
    return new Response(null, { status: 405, headers: { Allow: "GET" } });
  }
  const result = await pool.query("SELECT count(*)::integer AS total FROM public.fact_job_posting");
  return Response.json({ total: result.rows[0].total });
}
