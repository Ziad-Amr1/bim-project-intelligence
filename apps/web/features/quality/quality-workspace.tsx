"use client";

import { useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";
import { Play, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { DataTable } from "@/components/data-display/data-table";
import { KpiCard } from "@/components/data-display/kpi-card";
import { StatusBadge } from "@/components/data-display/status-badge";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { apiFetch } from "@/lib/api/client";
import { useProjectOverview, useQualityFindings } from "@/lib/api/hooks";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import type { QualityFinding, QualityReport } from "@/lib/api/types";

export function QualityWorkspace() {
  const queryClient = useQueryClient();
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);
  const { data: overview } = useProjectOverview(selectedProjectId);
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
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["quality-findings"] });
      queryClient.invalidateQueries({ queryKey: ["project-overview"] });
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
        cell: ({ row }) => <Badge variant="outline" className="technical-id">{row.original.rule_id}</Badge>,
      },
      {
        accessorKey: "message",
        header: "Finding",
        cell: ({ row }) => <span className="text-foreground">{row.original.message}</span>,
      },
      {
        accessorKey: "category",
        header: "Category",
        cell: ({ row }) => <span className="text-muted-foreground">{row.original.category}</span>,
      },
      {
        accessorKey: "element_global_id",
        header: "Element GlobalId",
        cell: ({ row }) => (
          <span className="technical-id text-muted-foreground">{row.original.element_global_id || "Model-wide"}</span>
        ),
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
  const summary = overview?.kpis;
  const activeVersion = (overview?.recent_versions || []).find((v) => v.id === versionId);
  const isProcessed = activeVersion ? activeVersion.status === "processed" : true;

  return (
    <div className="space-y-4">
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Total Findings"
          value={formatSafe(summary?.quality_findings_total ?? data?.total ?? 0)}
          icon={ShieldCheck}
          accent="primary"
        />
        <KpiCard label="Errors" value={bySeverity.error ?? summary?.quality_errors ?? 0} accent="neutral" hint="Blocking information defects" />
        <KpiCard label="Warnings" value={bySeverity.warning ?? summary?.quality_warnings ?? 0} accent="warning" hint="Missing or inconsistent parameters" />
        <KpiCard label="Info" value={bySeverity.info ?? summary?.quality_info ?? 0} accent="info" hint="Advisory model hygiene checks" />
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
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
            >
              {runChecks.error instanceof Error ? runChecks.error.message : "Failed to run quality checks"}
            </p>
          )}
          <Tabs value={severityTab} onValueChange={setSeverityTab}>
            <TabsList>
              <TabsTrigger value="all">All</TabsTrigger>
              <TabsTrigger value="error">Errors</TabsTrigger>
              <TabsTrigger value="warning">Warnings</TabsTrigger>
              <TabsTrigger value="info">Info</TabsTrigger>
            </TabsList>
          </Tabs>

          {!versionId ? (
            <EmptyState icon={ShieldCheck} title="No model version" description="Process an IFC model to run checks." />
          ) : isError ? (
            <ErrorState onRetry={() => refetch()} />
          ) : isLoading ? (
            <p className="text-xs text-muted-foreground">Loading findings…</p>
          ) : (
            <DataTable
              columns={columns}
              data={data?.items || []}
              searchPlaceholder="Search rule, message, GlobalId…"
              pageSize={15}
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function formatSafe(n: number): string {
  return n.toLocaleString("en-US");
}
