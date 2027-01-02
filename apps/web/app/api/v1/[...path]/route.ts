import { NextRequest } from "next/server";

import { proxyToRekaApi } from "@/lib/server/api-proxy";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

async function handle(request: NextRequest, context: RouteContext): Promise<Response> {
  const { path } = await context.params;
  const joined = (path || []).map((seg) => encodeURIComponent(seg)).join("/");
  return proxyToRekaApi(request, `/api/v1/${joined}`);
}

export const GET = handle;
export const POST = handle;
export const PUT = handle;
export const PATCH = handle;
export const DELETE = handle;
export const HEAD = handle;
export const OPTIONS = handle;
