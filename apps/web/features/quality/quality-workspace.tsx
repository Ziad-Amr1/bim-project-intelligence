"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";
import { AlertCircle, AlertTriangle, ArrowUpRight, Info, Play, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { CopyId } from "@/components/data-display/copy-id-button";
import { DataTable } from "@/components/data-display/data-table";
import { KpiCard } from "@/components/data-display/kpi-card";
import { StatusBadge } from "@/components/data-display/status-badge";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { apiFetch } from "@/lib/api/client";
import { useProjectOverview, useQualityFindings } from "@/lib/api/hooks";
import { toast } from "@/lib/store/toast-store";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import type { QualityFinding, QualityReport } from "@/lib/api/types";
import { downloadCsv } from "@/lib/utils/csv";

const CATEGORY_LABELS: Record<string, string> = {
  missing_data: "Missing Data",
  consistency: "Consistency",
  spatial: "Spatial Assignment",
  quantities: "Quantities",
};

function formatCategory(raw: string): string {
  return (
    CATEGORY_LABELS[raw] ||
    raw
      .split("_")
      .map((w) => (w ? w[0].toUpperCase() + w.slice(1) : w))
      .join(" ")
  );
}

export function QualityWorkspace() {
  const queryClient = useQueryClient();
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);
  const { data: overview } = useProjectOverview(selectedProjectId, selectedVersionId);
  const versionId = selectedVersionId || overview?.selected_version?.id || null;

  const [severityTab, setSeverityTab] = useState("all");
  const { data, isLoading, isError, refetch } = useQualityFindings(versionId, {
    severity: severityTab === "all" ? undefined : severityTab,
  });

  const runChecks = useMutation({
    mutationFn: () =>
      apiFetch<QualityReport>(`/api/v1/model-versions/${versionId}/quality-checks`, {
        method: "POST",
      }),
    onSuccess: (report) => {
      queryClient.invalidateQueries({ queryKey: ["quality-findings"] });
      queryClient.invalidateQueries({ queryKey: ["project-overview"] });
      const errCount = report.by_severity?.error ?? 0;
      const warnCount = report.by_severity?.warning ?? 0;
      if (errCount > 0) {
        toast.error("Quality checks detected errors", {
          description: `${errCount} error(s) and ${warnCount} warning(s) found.`,
          dedupeKey: `quality-run-${versionId}`,
        });
      } else if (warnCount > 0) {
        toast.warning("Quality checks completed with warnings", {
          description: `${warnCount} warning(s) found across ${report.total} total findings.`,
          dedupeKey: `quality-run-${versionId}`,
        });
      } else {
        toast.success("Quality checks passed", {
          description: "No errors or warnings detected on this model version.",
          dedupeKey: `quality-run-${versionId}`,
        });
      }
    },
    onError: (err) => {
      toast.error("Quality checks failed", {
        description: err instanceof Error ? err.message : "Could not run validation checks.",
      });
    },
  });

  const columns = useMemo<ColumnDef<QualityFinding, unknown>[]>(
    () => [
      {
        accessorKey: "severity",
        header: "Severity",
        cell: ({ row }) => <StatusBadge status={row.original.severity} />,
      },
      {
        accessorKey: "rule_id",
        header: "Rule",
        cell: ({ row }) => (
          <Badge variant="outline" className="technical-id">
            {row.original.rule_id}
          </Badge>
        ),
      },
      {
        accessorKey: "message",
        header: "Finding",
        cell: ({ row }) => <span className="text-foreground">{row.original.message}</span>,
      },
      {
        accessorKey: "category",
        header: "Category",
        cell: ({ row }) => (
          <span className="text-muted-foreground">{formatCategory(row.original.category)}</span>
        ),
      },
      {
        accessorKey: "element_global_id",
        header: "Element",
        cell: ({ row }) => {
          const gid = row.original.element_global_id;
          if (!gid) return <span className="text-xs text-muted-foreground">Model-wide</span>;
          return (
            <div className="flex flex-wrap items-center gap-2">
              <CopyId value={gid} />
              <Link
                href={`/models?element=${encodeURIComponent(gid)}`}
                className="inline-flex items-center gap-0.5 text-xs font-medium text-primary hover:underline"
                title="Inspect element in Model Explorer"
              >
                Inspect
                <ArrowUpRight className="size-3" aria-hidden="true" />
              </Link>
              <Link
                href={`/viewer?issue=${encodeURIComponent(row.original.id)}`}
                className="inline-flex items-center gap-0.5 text-xs font-medium text-muted-foreground hover:text-primary hover:underline"
                title="Locate issue in 3D View"
              >
                3D
                <ArrowUpRight className="size-3" aria-hidden="true" />
              </Link>
            </div>
          );
        },
      },
      {
        accessorKey: "status",
        header: "Status",
        cell: ({ row }) => <StatusBadge status={row.original.status} label={row.original.status} />,
      },
    ],
    [],
  );

  const bySeverity = data?.by_severity || {};
  const errorCount = bySeverity.error ?? overview?.kpis.quality_errors ?? 0;
  const warningCount = bySeverity.warning ?? overview?.kpis.quality_warnings ?? 0;
  const infoCount = bySeverity.info ?? overview?.kpis.quality_info ?? 0;
  const totalCount = errorCount + warningCount + infoCount;

  const activeVersion = (overview?.recent_versions || []).find((v) => v.id === versionId);
  const isProcessed = activeVersion ? activeVersion.status === "processed" : true;

  function handleExportCsv() {
    downloadCsv(
      "reka-quality-findings.csv",
      ["Severity", "Rule", "Finding", "Category", "Element GlobalId", "Status"],
      (data?.items || []).map((f) => [
        f.severity,
        f.rule_id,
        f.message,
        formatCategory(f.category),
        f.element_global_id || "Model-wide",
        f.status,
      ]),
    );
  }

  return (
    <div className="space-y-4">
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Total Findings"
          value={totalCount.toLocaleString("en-US")}
          icon={ShieldCheck}
          accent="primary"
        />
        <KpiCard
          label="Errors"
          value={errorCount.toLocaleString("en-US")}
          icon={AlertCircle}
          accent="neutral"
          hint="Blocking information defects"
        />
        <KpiCard
          label="Warnings"
          value={warningCount.toLocaleString("en-US")}
          icon={AlertTriangle}
          accent="warning"
          hint="Missing or inconsistent parameters"
        />
        <KpiCard
          label="Info"
          value={infoCount.toLocaleString("en-US")}
          icon={Info}
          accent="info"
          hint="Advisory model hygiene checks"
        />
      </section>

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Validation Findings</CardTitle>
            <CardDescription>
              Required property checks, missing types, spatial assignment, and quantity coverage
            </CardDescription>
          </div>
          <Button
            variant="outline"
            size="sm"
            disabled={!versionId || runChecks.isPending || !isProcessed}
            title={!isProcessed ? "Quality checks require a processed model version" : undefined}
            onClick={() => runChecks.mutate()}
          >
            <Play className="size-3.5" aria-hidden="true" />
            {runChecks.isPending ? "Running…" : "Run Checks"}
          </Button>
        </CardHeader>
        <CardContent className="space-y-4">
          {runChecks.isError && (
            <p
              role="alert"
              className="rounded-md border border-status-error/30 bg-status-error/10 px-3 py-2 text-xs text-status-error"
            >
              {runChecks.error instanceof Error ? runChecks.error.message : "Failed to run quality checks"}
            </p>
          )}
          <Tabs value={severityTab} onValueChange={setSeverityTab}>
            <TabsList>
              <TabsTrigger value="all">All ({totalCount})</TabsTrigger>
              <TabsTrigger value="error">Errors ({errorCount})</TabsTrigger>
              <TabsTrigger value="warning">Warnings ({warningCount})</TabsTrigger>
              <TabsTrigger value="info">Info ({infoCount})</TabsTrigger>
            </TabsList>
          </Tabs>

          {!versionId ? (
            <EmptyState icon={ShieldCheck} title="No model version" description="Process an IFC model to run checks." />
          ) : isError ? (
            <ErrorState onRetry={() => refetch()} />
          ) : isLoading ? (
            <p className="text-xs text-muted-foreground">Loading findings…</p>
          ) : (data?.items || []).length === 0 ? (
            <EmptyState
              icon={ShieldCheck}
              title={
                severityTab === "all"
                  ? "No quality findings detected"
                  : `No ${severityTab} findings for this version`
              }
              description={
                severityTab === "all"
                  ? "All checked elements passed the active quality rules."
                  : "Switch to another severity tab or re-run checks after uploading a new revision."
              }
            />
          ) : (
            <DataTable
              columns={columns}
              data={data?.items || []}
              searchPlaceholder="Search rule, message, GlobalId…"
              pageSize={15}
              onExportCsv={handleExportCsv}
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
