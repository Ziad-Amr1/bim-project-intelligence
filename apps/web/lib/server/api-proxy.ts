import { NextRequest, NextResponse } from "next/server";

const HOP_BY_HOP_HEADERS = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
  "host",
]);

const ALLOWED_REQUEST_HEADERS = new Set([
  "accept",
  "accept-encoding",
  "accept-language",
  "authorization",
  "content-length",
  "content-type",
  "x-request-id",
  "x-idempotency-key",
  "x-reka-diagnostic-id",
]);

const DEFAULT_TIMEOUT_MS = 30_000;
const UPLOAD_TIMEOUT_MS = 300_000;

export function resolveRuntimeApiOrigin(): URL {
  const raw = (
    process.env.REKA_API_URL ||
    process.env.NEXT_PUBLIC_API_URL ||
    "http://127.0.0.1:8000"
  ).trim();

  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    throw new Error(`Invalid REKA_API_URL configured on server: ${raw}`);
  }
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new Error(`Unsupported REKA_API_URL protocol: ${parsed.protocol}`);
  }
  if (!parsed.hostname) {
    throw new Error("REKA_API_URL must include a hostname");
  }
  // Strip any path/query/hash/userinfo from base origin
  return new URL(`${parsed.protocol}//${parsed.host}`);
}

export function buildSafeUpstreamUrl(
  upstreamPath: string,
  search: string,
  origin?: URL,
): URL {
  const base = origin ?? resolveRuntimeApiOrigin();

  if (
    !upstreamPath.startsWith("/") ||
    upstreamPath.startsWith("//") ||
    upstreamPath.includes("..") ||
    upstreamPath.includes("\\") ||
    upstreamPath.includes("://")
  ) {
    throw new Error(`Blocked unsafe proxy path: ${upstreamPath}`);
  }

  const allowed =
    upstreamPath === "/health" ||
    upstreamPath === "/ready" ||
    upstreamPath === "/api/v1" ||
    upstreamPath.startsWith("/api/v1/");
  if (!allowed) {
    throw new Error(`Disallowed proxy path: ${upstreamPath}`);
  }

  const target = new URL(upstreamPath, base);
  if (target.origin !== base.origin) {
    throw new Error("Proxy target origin mismatch");
  }
  if (search) {
    target.search = search;
  }
  return target;
}

export async function proxyToRekaApi(
  request: NextRequest,
  upstreamPath: string,
): Promise<Response> {
  let targetUrl: URL;
  try {
    targetUrl = buildSafeUpstreamUrl(upstreamPath, request.nextUrl.search);
  } catch (err) {
    return NextResponse.json(
      { detail: err instanceof Error ? err.message : "Invalid API proxy configuration" },
      { status: 400 },
    );
  }

  const forwardHeaders = new Headers();
  request.headers.forEach((value, key) => {
    const lower = key.toLowerCase();
    if (ALLOWED_REQUEST_HEADERS.has(lower) && !HOP_BY_HOP_HEADERS.has(lower)) {
      forwardHeaders.set(key, value);
    }
  });

  const diagId = request.headers.get("x-reka-diagnostic-id") || crypto.randomUUID();
  forwardHeaders.set("x-reka-diagnostic-id", diagId);

  const method = request.method.toUpperCase();
  const hasBody = method !== "GET" && method !== "HEAD" && request.body !== null;
  const contentType = (request.headers.get("content-type") || "").toLowerCase();
  const isMultipart = contentType.includes("multipart/form-data");
  const timeoutMs = isMultipart ? UPLOAD_TIMEOUT_MS : DEFAULT_TIMEOUT_MS;

  const init: RequestInit & { duplex?: "half" } = {
    method,
    headers: forwardHeaders,
    cache: "no-store",
    redirect: "manual",
    signal: AbortSignal.timeout(timeoutMs),
  };

  if (hasBody) {
    init.body = request.body;
    init.duplex = "half";
  }

  try {
    const upstream = await fetch(targetUrl.toString(), init);

    const responseHeaders = new Headers();
    upstream.headers.forEach((value, key) => {
      const lower = key.toLowerCase();
      if (!HOP_BY_HOP_HEADERS.has(lower) && lower !== "content-encoding") {
        responseHeaders.set(key, value);
      }
    });

    if (upstream.status === 204 || upstream.status === 304) {
      return new Response(null, {
        status: upstream.status,
        statusText: upstream.statusText,
        headers: responseHeaders,
      });
    }

    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: responseHeaders,
    });
  } catch (err) {
    const isTimeout =
      err instanceof DOMException
        ? err.name === "TimeoutError" || err.name === "AbortError"
        : err instanceof Error && err.name === "TimeoutError";
    if (isTimeout) {
      return NextResponse.json(
        {
          detail: `REKA API request timed out after ${Math.round(timeoutMs / 1000)}s.`,
          error_code: "REKA-NET-003",
          diagnostic_id: diagId,
          user_message: "The operation took too long to respond and timed out.",
          recovery_action: "Retry the operation. For very large IFC files, allow background processing to finish.",
          retryable: true,
        },
        { status: 504, headers: { "X-REKA-Diagnostic-ID": diagId } },
      );
    }
    return NextResponse.json(
      {
        detail: `REKA API service is unreachable at ${targetUrl.origin}. Verify the API service is running.`,
        error_code: "REKA-NET-002",
        diagnostic_id: diagId,
        user_message: "The web workspace could not connect to the local REKA API service.",
        recovery_action: "Check the Launcher to ensure the API Service is running, then refresh the page.",
        retryable: true,
      },
      { status: 502, headers: { "X-REKA-Diagnostic-ID": diagId } },
    );
  }
}
