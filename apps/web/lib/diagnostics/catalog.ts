import rawCatalog from "../../../../shared/diagnostics/error-catalog.json";

export interface ErrorCatalogEntry {
  code: string;
  component: string;
  category: string;
  severity: "debug" | "info" | "warning" | "error" | "critical" | string;
  title: string;
  user_message: string;
  technical_description: string;
  recovery_action: string;
  retryable: boolean;
  recoverable: boolean;
  support_required: boolean;
}

export const ERROR_CATALOG_VERSION: string = rawCatalog.catalog_version;
export const ERROR_CATALOG: readonly ErrorCatalogEntry[] = rawCatalog.errors;

const BY_CODE = new Map<string, ErrorCatalogEntry>(
  ERROR_CATALOG.map((entry) => [entry.code, entry]),
);

export function lookupErrorDefinition(code?: string | null): ErrorCatalogEntry | undefined {
  if (!code) return undefined;
  return BY_CODE.get(code);
}
