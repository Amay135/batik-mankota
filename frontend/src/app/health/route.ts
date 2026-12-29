export const dynamic = "force-dynamic";

// Liveness proses Next.js; kesehatan backend/DB/Redis dicek lewat /api/v1/health/.
export function GET() {
  return Response.json({ status: "ok" });
}
