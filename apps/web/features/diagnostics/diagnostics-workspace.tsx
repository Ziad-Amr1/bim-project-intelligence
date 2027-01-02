"use client";

import { useRef, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Copy,
  Download,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/data-display/status-badge";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { ElasticScrollArea } from "@/components/motion/elastic-scroll-area";
import { ParticleBurst } from "@/components/motion/particle-burst";
import { SelectionToolbar } from "@/components/motion/selection-toolbar";
import { DiagnosticsHealthSkeleton } from "@/components/motion/skeleton";
import { apiFetch } from "@/lib/api/client";
import { ERROR_CATALOG_VERSION } from "@/lib/diagnostics/catalog";
import { toast } from "@/lib/store/toast-store";

interface ComponentHealth {
  status: string;
  detail: string;
}

interface DiagnosticsHealthResponse {
  status: string;
  version: string;
  checked_at: string;
  components: Record<string, ComponentHealth>;
  recent_error_count: number;
}

interface DiagnosticErrorRecord {
  error_code?: string;
  diagnostic_id?: string;
  timestamp?: string;
  component?: string;
  severity?: string;
  level?: string;
  title?: string;
  user_message?: string;
  message?: string;
  recovery_action?: string;
  retryable?: boolean;
}

interface ReportPreviewResponse {
  app_version: string;
  generated_at: string;
  files: string[];
  recent_errors_count: number;
  log_files_count: number;
  privacy_notice: string;
  submission_configured: boolean;
}

export function DiagnosticsWorkspace() {
  const [search, setSearch] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [selectedErr, setSelectedErr] = useState<DiagnosticErrorRecord | null>(null);
  const [submitModalOpen, setSubmitModalOpen] = useState(false);
  const [consentChecked, setConsentChecked] = useState(false);
  const [userNote, setUserNote] = useState("");
  const [exporting, setExporting] = useState(false);
  const [exportSuccessTick, setExportSuccessTick] = useState(0);
  const errorDetailRef = useRef<HTMLDivElement | null>(null);

  const healthQuery = useQuery({
    queryKey: ["diagnostics-health"],
    queryFn: () => apiFetch<DiagnosticsHealthResponse>("/api/v1/diagnostics/health"),
  });

  const errorsQuery = useQuery({
    queryKey: ["diagnostics-errors", severityFilter, search],
    queryFn: () => {
      const qs = new URLSearchParams();
      if (severityFilter) qs.set("severity", severityFilter);
      if (search.trim()) qs.set("search", search.trim());
      qs.set("limit", "100");
      return apiFetch<{ total: number; items: DiagnosticErrorRecord[] }>(
        `/api/v1/diagnostics/errors?${qs.toString()}`,
      );
    },
  });

  const previewQuery = useQuery({
    queryKey: ["diagnostics-report-preview"],
    queryFn: () => apiFetch<ReportPreviewResponse>("/api/v1/diagnostics/report/preview"),
    enabled: submitModalOpen,
  });

  const submitMutation = useMutation({
    mutationFn: () =>
      apiFetch<{ submitted: boolean; status_code: number }>("/api/v1/diagnostics/report/submit", {
        method: "POST",
        body: JSON.stringify({ approved: consentChecked, note: userNote.trim() || null }),
      }),
    onSuccess: () => {
      toast.success("Diagnostic report submitted", {
        description: "Your approved report was delivered over HTTPS.",
      });
      setSubmitModalOpen(false);
      setConsentChecked(false);
      setUserNote("");
    },
    onError: (err) => {
      toast.error("Submission unavailable", {
        description: err instanceof Error ? err.message : "Could not submit diagnostic report.",
      });
    },
  });

  async function handleExportZip() {
    setExporting(true);
    try {
      const res = await fetch("/api/v1/diagnostics/report/export", { method: "POST" });
      if (!res.ok) {
        throw new Error(`Export failed with HTTP ${res.status}`);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const cd = res.headers.get("Content-Disposition") || "";
      const match = cd.match(/filename="?([^"]+)"?/i);
      a.download = match ? match[1] : `REKA-Diagnostic-Report.zip`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      setExportSuccessTick((n) => n + 1);
      toast.success("Diagnostic report exported", {
        description: "Redacted ZIP saved locally with system health and recent logs.",
      });
    } catch (err) {
      toast.error("Could not export diagnostic report", {
        description: err instanceof Error ? err.message : "Unexpected export error",
      });
    } finally {
      setExporting(false);
    }
  }

  async function handleCopySummary() {
    const h = healthQuery.data;
    const summary = [
      `REKA Version: ${h?.version || "0.3.1"}`,
      `Catalog Version: ${ERROR_CATALOG_VERSION}`,
      `Overall Status: ${h?.status || "unknown"}`,
      `Recent Errors: ${h?.recent_error_count ?? 0}`,
      `Checked At: ${h?.checked_at || new Date().toISOString()}`,
    ].join("\n");
    try {
      await navigator.clipboard.writeText(summary);
      toast.info("Diagnostic summary copied", { sound: false });
    } catch {
      toast.error("Clipboard unavailable");
    }
  }

  const components = Object.entries(healthQuery.data?.components || {});
  const errors = errorsQuery.data?.items || [];

  return (
    <div className="space-y-5">
      {/* System Status */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>System Health & Diagnostics</CardTitle>
            <CardDescription>
              Live component checks (v{healthQuery.data?.version || "0.3.1"} · Error Catalog v{ERROR_CATALOG_VERSION})
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                healthQuery.refetch();
                errorsQuery.refetch();
              }}
            >
              <RefreshCw className="size-3.5" aria-hidden="true" />
              Check System Health
            </Button>
            <Button size="sm" variant="outline" onClick={handleCopySummary}>
              <Copy className="size-3.5" aria-hidden="true" />
              Copy Info
            </Button>
            <Button size="sm" onClick={handleExportZip} disabled={exporting}>
              <Download className="size-3.5" aria-hidden="true" />
              {exporting ? "Exporting…" : "Export Diagnostic Report"}
            </Button>
            <ParticleBurst trigger={exportSuccessTick} />
            <Button size="sm" variant="outline" onClick={() => setSubmitModalOpen(true)}>
              <Send className="size-3.5" aria-hidden="true" />
              Preview & Submit
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {healthQuery.isError ? (
            <ErrorState onRetry={() => healthQuery.refetch()} />
          ) : healthQuery.isLoading ? (
            <DiagnosticsHealthSkeleton />
          ) : (
            <div className="reka-fade-in grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
              {components.map(([name, info]) => {
                const ok = info.status === "healthy" || info.status === "configured";
                return (
                  <div
                    key={name}
                    className="rounded-lg border border-border bg-elevated/60 p-3.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold capitalize text-foreground">
                        {name.replace("_", " ")}
                      </span>
                      <StatusBadge
                        status={ok ? "processed" : info.status === "local_only" ? "info" : "failed"}
                        label={info.status.replace("_", " ")}
                      />
                    </div>
                    <p className="mt-1.5 text-[11px] leading-relaxed text-muted-foreground">
                      {info.detail}
                    </p>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Recent Errors */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Recent Errors & Diagnostic Events</CardTitle>
            <CardDescription>
              Structured, privacy-redacted records from errors.log ({errors.length} shown)
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative w-56">
              <Search className="pointer-events-none absolute start-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search code, ID, component…"
                className="ps-8"
              />
            </div>
            <Select
              aria-label="Filter errors by severity"
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
            >
              <option value="">All severities</option>
              <option value="critical">Critical</option>
              <option value="error">Error</option>
              <option value="warning">Warning</option>
            </Select>
          </div>
        </CardHeader>
        <CardContent>
          {errorsQuery.isLoading ? (
            <p className="text-xs text-muted-foreground">Loading recent error history…</p>
          ) : errors.length === 0 ? (
            <EmptyState
              icon={ShieldCheck}
              title="No recent errors recorded"
              description="REKA has not logged any errors matching your filters."
            />
          ) : (
            <div className="reka-fade-in grid grid-cols-1 gap-4 lg:grid-cols-3">
              <ElasticScrollArea className="max-h-[420px] space-y-2 pe-1 lg:col-span-2">
                {errors.map((rec, idx) => {
                  const active = selectedErr?.diagnostic_id === rec.diagnostic_id && selectedErr?.timestamp === rec.timestamp;
                  return (
                    <button
                      key={`${rec.diagnostic_id || idx}-${idx}`}
                      type="button"
                      onClick={() => setSelectedErr(rec)}
                      className={`mb-2 w-full rounded-lg border p-3 text-start transition-colors ${
                        active
                          ? "border-primary bg-primary/10"
                          : "border-border bg-elevated/50 hover:border-primary/40"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <Badge variant="outline" className="technical-id">
                            {rec.error_code || "REKA-LOG"}
                          </Badge>
                          <StatusBadge status={(rec.severity || rec.level || "error").toLowerCase()} />
                          <span className="text-xs font-semibold text-foreground">
                            {rec.title || rec.component || "Diagnostic Event"}
                          </span>
                        </div>
                        <span className="technical-id text-[10px] text-muted-foreground">
                          {rec.timestamp ? new Date(rec.timestamp).toLocaleString() : ""}
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                        {rec.user_message || rec.message}
                      </p>
                    </button>
                  );
                })}
              </ElasticScrollArea>

              <div ref={errorDetailRef} className="relative rounded-lg border border-border bg-elevated/60 p-4">
                <SelectionToolbar containerRef={errorDetailRef} />
                {selectedErr ? (
                  <div className="space-y-3 text-xs">
                    <div className="flex items-center gap-2">
                      <AlertCircle className="size-4 text-status-error" aria-hidden="true" />
                      <h3 className="font-semibold text-foreground">
                        {selectedErr.title || "Error Details"}
                      </h3>
                    </div>
                    <div className="space-y-1 rounded border border-border bg-surface p-2.5">
                      <p>
                        <span className="text-muted-foreground">Code: </span>
                        <span className="technical-id font-semibold text-foreground">
                          {selectedErr.error_code || "—"}
                        </span>
                      </p>
                      <p>
                        <span className="text-muted-foreground">Diagnostic ID: </span>
                        <span className="technical-id text-foreground">
                          {selectedErr.diagnostic_id || "—"}
                        </span>
                      </p>
                      <p>
                        <span className="text-muted-foreground">Component: </span>
                        <span className="text-foreground">{selectedErr.component || "—"}</span>
                      </p>
                    </div>
                    <div>
                      <p className="font-medium text-foreground">What happened</p>
                      <p className="mt-0.5 leading-relaxed text-muted-foreground">
                        {selectedErr.user_message || selectedErr.message}
                      </p>
                    </div>
                    {selectedErr.recovery_action && (
                      <div>
                        <p className="font-medium text-foreground">Recommended recovery</p>
                        <p className="mt-0.5 leading-relaxed text-muted-foreground">
                          {selectedErr.recovery_action}
                        </p>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="flex h-full flex-col items-center justify-center py-10 text-center text-xs text-muted-foreground">
                    <Activity className="mb-2 size-5 opacity-60" aria-hidden="true" />
                    Select an error on the left to view its safe explanation and recovery guidance.
                  </div>
                )}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Preview & Consent-Gated Submission Dialog */}
      <Dialog.Root open={submitModalOpen} onOpenChange={setSubmitModalOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[1px]" />
          <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-full max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-xl border border-border bg-surface p-6 shadow-modal focus:outline-none">
            <Dialog.Title className="text-base font-semibold text-foreground">
              Preview & Submit Diagnostic Report
            </Dialog.Title>
            <Dialog.Description className="mt-1 text-xs text-muted-foreground">
              Review everything included in the report before approving submission. No data is ever sent automatically.
            </Dialog.Description>

            <div className="mt-4 space-y-3 text-xs">
              {previewQuery.isLoading ? (
                <p className="text-muted-foreground">Preparing report preview…</p>
              ) : previewQuery.data ? (
                <>
                  <div className="rounded-lg border border-border bg-elevated p-3">
                    <p className="font-semibold text-foreground">
                      Included files ({previewQuery.data.files.length})
                    </p>
                    <ul className="mt-1.5 max-h-28 space-y-0.5 overflow-y-auto technical-id text-[11px] text-muted-foreground">
                      {previewQuery.data.files.map((f) => (
                        <li key={f}>• {f}</li>
                      ))}
                    </ul>
                    <p className="mt-2 flex items-center gap-1.5 text-[11px] text-success">
                      <CheckCircle2 className="size-3.5 shrink-0" aria-hidden="true" />
                      {previewQuery.data.privacy_notice}
                    </p>
                  </div>

                  {!previewQuery.data.submission_configured && (
                    <p className="rounded-md border border-warning/35 bg-warning/10 p-2.5 text-warning">
                      Remote error submission is currently disabled (<code>REKA_ERROR_REPORT_URL</code> is not configured).
                      Use <strong>Export Locally</strong> to save the ZIP report offline.
                    </p>
                  )}

                  <div className="space-y-1.5">
                    <label htmlFor="diag-note" className="text-xs font-medium text-foreground">
                      Optional note (sanitized)
                    </label>
                    <Input
                      id="diag-note"
                      value={userNote}
                      onChange={(e) => setUserNote(e.target.value)}
                      placeholder="Briefly describe what you were doing…"
                    />
                  </div>

                  <label className="flex cursor-pointer items-start gap-2 text-xs text-foreground">
                    <input
                      type="checkbox"
                      checked={consentChecked}
                      onChange={(e) => setConsentChecked(e.target.checked)}
                      className="mt-0.5"
                    />
                    <span>
                      I have reviewed the files listed above and explicitly approve sending this redacted diagnostic report.
                    </span>
                  </label>
                </>
              ) : null}
            </div>

            <div className="mt-5 flex flex-wrap items-center justify-end gap-2">
              <Button variant="outline" size="sm" onClick={() => setSubmitModalOpen(false)}>
                Cancel
              </Button>
              <Button variant="outline" size="sm" onClick={handleExportZip} disabled={exporting}>
                <Download className="size-3.5" aria-hidden="true" />
                Export Locally
              </Button>
              <Button
                size="sm"
                disabled={
                  !consentChecked ||
                  !previewQuery.data?.submission_configured ||
                  submitMutation.isPending
                }
                onClick={() => submitMutation.mutate()}
              >
                <Send className="size-3.5" aria-hidden="true" />
                {submitMutation.isPending ? "Sending…" : "Submit Report"}
              </Button>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
