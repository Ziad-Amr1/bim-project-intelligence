import { NextRequest } from "next/server";

import { proxyToRekaApi } from "@/lib/server/api-proxy";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request: NextRequest): Promise<Response> {
  return proxyToRekaApi(request, "/health");
}
