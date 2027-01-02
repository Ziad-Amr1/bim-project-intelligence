// Same-origin requests go through Next.js runtime API proxy (/api/v1/* and /api/health),
// which forwards at runtime to process.env.REKA_API_URL without build-time port baking.
const API_BASE_URL = "";

export class ApiError extends Error {
  status: number;
  errorCode?: string;
  diagnosticId?: string;
  recoveryAction?: string;
  retryable?: boolean;

  constructor(
    message: string,
    status: number,
    meta?: {
      errorCode?: string;
      diagnosticId?: string;
      recoveryAction?: string;
      retryable?: boolean;
    },
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.errorCode = meta?.errorCode;
    this.diagnosticId = meta?.diagnosticId;
    this.recoveryAction = meta?.recoveryAction;
    this.retryable = meta?.retryable;
  }
}

async function parseErrorPayload(res: Response): Promise<{
  message: string;
  errorCode?: string;
  diagnosticId?: string;
  recoveryAction?: string;
  retryable?: boolean;
}> {
  const headerDiagId = res.headers.get("X-REKA-Diagnostic-ID") || undefined;
  try {
    const body = await res.json();
    const message =
      typeof body?.user_message === "string"
        ? body.user_message
        : typeof body?.detail === "string"
          ? body.detail
          : Array.isArray(body?.detail)
            ? body.detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join("; ")
            : `Request failed with status ${res.status}`;
    return {
      message,
      errorCode: typeof body?.error_code === "string" ? body.error_code : undefined,
      diagnosticId:
        typeof body?.diagnostic_id === "string" ? body.diagnostic_id : headerDiagId,
      recoveryAction:
        typeof body?.recovery_action === "string" ? body.recovery_action : undefined,
      retryable: typeof body?.retryable === "boolean" ? body.retryable : undefined,
    };
  } catch {
    return {
      message: `Request failed with status ${res.status}`,
      diagnosticId: headerDiagId,
    };
  }
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (!headers.has("X-REKA-Diagnostic-ID") && typeof crypto !== "undefined" && crypto.randomUUID) {
    headers.set("X-REKA-Diagnostic-ID", crypto.randomUUID());
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });

  if (!res.ok) {
    const parsed = await parseErrorPayload(res);
    throw new ApiError(parsed.message, res.status, parsed);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export function apiBaseUrl(): string {
  return API_BASE_URL;
}
