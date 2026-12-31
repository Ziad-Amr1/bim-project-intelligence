"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useMemo } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  Box,
  Building,
  CheckCircle2,
  Layers,
  Ruler,
  ShieldCheck,
  Upload,
} from "lucide-react";

import { BrandMark } from "@/components/brand/brand-logo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { KpiCard } from "@/components/data-display/kpi-card";
import { StatusBadge } from "@/components/data-display/status-badge";
import { ErrorState } from "@/components/feedback/error-state";
import { OverviewSkeleton } from "@/components/feedback/overview-skeleton";
import { useProjectDetail, useProjectOverview } from "@/lib/api/hooks";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import { formatDateTime, formatNumber, formatPercent } from "@/lib/utils/format";
import { CategoryBreakdownChart } from "./category-breakdown-chart";
import { LevelDistributionChart } from "./level-distribution-chart";
import { RevisionDeltaCard } from "./revision-delta-card";

export function OverviewWorkspace() {
  const queryClient = useQueryClient();
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);
  const setSelectedVersion = useWorkspaceStore((s) => s.setSelectedVersion);

  const { data: detail } = useProjectDetail(selectedProjectId);
  const { data, isLoading, isError, error, refetch, isFetching } = useProjectOverview(
    selectedProjectId,
    selectedVersionId,
  );

  const hasActiveJobs = useMemo(
    () =>
      (detail?.versions || []).some(
        (v) => v.status === "queued" || v.status === "processing",
      ),
    [detail?.versions],
  );

  useEffect(() => {
    if (!hasActiveJobs) return;
    const timer = setInterval(() => {
      queryClient.invalidateQueries({ queryKey: ["project", selectedProjectId] });
      queryClient.invalidateQueries({ queryKey: ["project-overview"] });
    }, 4000);
    return () => clearInterval(timer);
  }, [hasActiveJobs, queryClient, selectedProjectId]);

  if (!selectedProjectId || (isLoading && !data)) {
    return <OverviewSkeleton />;
  }

  if (isError || !data) {
    return (
      <ErrorState
        title="Could not load Project Overview"
        description={
          error instanceof Error
            ? `${error.message} — verify the FastAPI service is running at http://localhost:8000.`
            : undefined
        }
        onRetry={() => refetch()}
      />
    );
  }

  const { kpis, selected_version } = data;
  const totalMaterialsCount = data.materials.reduce((acc, m) => acc + m.element_count, 0);
  const sortedVersions = [...data.recent_versions].sort(
    (a, b) => new Date(b.uploaded_at).getTime() - new Date(a.uploaded_at).getTime(),
  );

  return (
    <div className="space-y-5">
      {/* Project Context Banner */}
      <section className="relative overflow-hidden rounded-xl border border-border bg-surface p-4 pt-5 shadow-surface">
        <div className="absolute inset-x-0 top-0 z-10 h-1 bg-brand" aria-hidden="true" />
        <div className="pointer-events-none absolute inset-0" aria-hidden="true">
          <Image
            src="/branding/backgrounds/bg-dark-architectural.svg"
            alt=""
            width={1920}
            height={1080}
            unoptimized
            className="hidden h-full w-full object-cover object-center dark:block"
          />
          <Image
            src="/branding/backgrounds/bg-light-architectural.svg"
            alt=""
            width={1920}
            height={1080}
            unoptimized
            className="block h-full w-full object-cover object-center dark:hidden"
          />
        </div>
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className="hidden items-center justify-center rounded-md border border-[#2E2948] bg-[#110F1C] p-1 dark:flex"
                aria-hidden="true"
              >
                <BrandMark variant="monogram" size={26} className="rounded-none" />
              </span>
              {data.project_code && (
                <Badge variant="outline" className="technical-id border-primary/30 bg-surface/85">
                  {data.project_code}
                </Badge>
              )}
              <span className="text-xs text-muted-foreground">
                {data.models_count} linked {data.models_count === 1 ? "model" : "models"} · {data.versions_count}{" "}
                revisions
              </span>
            </div>
            <h2 className="mt-1.5 text-xl font-semibold tracking-tight text-foreground">{data.project_name}</h2>
            <p className="font-editorial mt-1 text-sm italic text-muted-foreground">
              Understand your building. Transform your project data.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {isFetching && <span className="text-xs text-muted-foreground">Refreshing…</span>}
            <Button asChild variant="outline" size="sm">
              <Link href="/models">
                Explore Elements
                <ArrowRight className="size-3.5 rtl:-scale-x-100" aria-hidden="true" />
              </Link>
            </Button>
            <Button asChild size="sm">
              <Link href="/projects">
                <Upload className="size-3.5" aria-hidden="true" />
                Upload IFC
              </Link>
            </Button>
          </div>
        </div>

        {selected_version && (
          <div className="relative mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 rounded border border-border bg-elevated/95 px-3 py-2.5 text-xs">
            <div className="flex items-center gap-2">
              <Layers className="size-3.5 text-primary" aria-hidden="true" />
              <span className="text-muted-foreground">Active version:</span>
              <span className="font-medium text-foreground">{selected_version.version_label}</span>
            </div>
            {selected_version.ifc_schema && (
              <Badge variant="secondary" className="technical-id">
                {selected_version.ifc_schema}
              </Badge>
            )}
            <StatusBadge status={selected_version.status} />
            <span className="text-muted-foreground">
              Source: <span className="text-foreground">{selected_version.source_application}</span>
            </span>
            <span className="technical-id text-muted-foreground">{selected_version.file_name}</span>
            <span className="text-muted-foreground">
              Processed: {formatDateTime(selected_version.processed_at || selected_version.uploaded_at)}
            </span>
          </div>
        )}

        {selected_version?.status !== "processed" && selected_version && (
          <p className="relative mt-3 text-xs text-warning">
            Selected version is currently <strong>{selected_version.status}</strong>. Showing the most recent
            processed data available for project aggregates where applicable.
          </p>
        )}
      </section>

      {/* Primary KPI Grid */}
      <section aria-label="Key project metrics" className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Total Elements"
          value={formatNumber(kpis.total_elements)}
          icon={Box}
          accent="primary"
          hint={`${formatNumber(kpis.total_types)} unique types · ${kpis.levels_count} levels`}
        />
        <KpiCard
          label="Data Completeness"
          value={formatPercent(kpis.completeness_percent)}
          icon={CheckCircle2}
          accent={kpis.completeness_percent >= 85 ? "success" : "warning"}
          hint={`${formatNumber(kpis.missing_properties_elements)} elements missing required properties`}
        />
        <KpiCard
          label="Total Area Quantity"
          value={formatNumber(kpis.total_area_m2, 1)}
          unit="m²"
          icon={Ruler}
          accent="info"
          hint="Sum of canonical IFC area quantities"
        />
        <KpiCard
          label="Total Volume Quantity"
          value={formatNumber(kpis.total_volume_m3, 1)}
          unit="m³"
          icon={Building}
          accent="info"
          hint="Sum of canonical IFC volume quantities"
        />
      </section>

      <section className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <MiniMetric label="Walls" value={kpis.walls_count} />
        <MiniMetric label="Doors" value={kpis.doors_count} />
        <MiniMetric label="Windows" value={kpis.windows_count} />
        <MiniMetric
          label="Quality Findings"
          value={kpis.quality_findings_total}
          tone={kpis.quality_findings_total > 0 ? "warning" : "success"}
        />
      </section>

      {/* Charts & Quality */}
      <section className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader>
            <div>
              <CardTitle>Elements by Category</CardTitle>
              <CardDescription>Model composition with fixed category color mapping and share of total</CardDescription>
            </div>
            <Badge variant="secondary" className="technical-id">
              n = {formatNumber(kpis.total_elements)}
            </Badge>
          </CardHeader>
          <CardContent>
            {data.elements_by_category.length ? (
              <CategoryBreakdownChart items={data.elements_by_category} />
            ) : (
              <p className="py-16 text-center text-xs text-muted-foreground">
                Process an IFC model to see category distribution.
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Quality & Information Health</CardTitle>
              <CardDescription>Information requirement and consistency checks</CardDescription>
            </div>
            <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <div className="mb-1.5 flex items-center justify-between text-xs">
                <span className="text-muted-foreground">Property completeness</span>
                <span className="metric-value font-semibold text-foreground">
                  {formatPercent(kpis.completeness_percent)}
                </span>
              </div>
              <Progress value={kpis.completeness_percent} />
            </div>

            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="rounded border border-status-error/20 bg-status-error/10 p-2">
                <div className="metric-value text-lg font-semibold text-status-error">{kpis.quality_errors}</div>
                <div className="text-[11px] text-muted-foreground">Errors</div>
              </div>
              <div className="rounded border border-warning/25 bg-warning/10 p-2">
                <div className="metric-value text-lg font-semibold text-warning">{kpis.quality_warnings}</div>
                <div className="text-[11px] text-muted-foreground">Warnings</div>
              </div>
              <div className="rounded border border-info/25 bg-info/10 p-2">
                <div className="metric-value text-lg font-semibold text-info">{kpis.quality_info}</div>
                <div className="text-[11px] text-muted-foreground">Info</div>
              </div>
            </div>

            <div className="space-y-2">
              <p className="text-xs font-medium text-muted-foreground">Findings by rule</p>
              {data.findings_by_rule.length === 0 ? (
                <p className="text-xs text-muted-foreground">No rule violations detected on this version.</p>
              ) : (
                <ul className="divide-y divide-border rounded border border-border">
                  {data.findings_by_rule.slice(0, 5).map((rule) => (
                    <li key={rule.rule_id} className="flex items-center justify-between gap-2 px-3 py-2">
                      <div className="min-w-0">
                        <span className="technical-id block truncate text-foreground">{rule.rule_id}</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="metric-value text-xs font-semibold">{rule.count}</span>
                        <StatusBadge status={rule.severity} />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <Button asChild variant="outline" size="sm" className="w-full">
              <Link href="/quality">Review All Quality Findings</Link>
            </Button>
          </CardContent>
        </Card>
      </section>

      {/* Levels, Materials, Revision Delta */}
      <section className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Distribution by Level</CardTitle>
              <CardDescription>Elements grouped by spatial storey assignment</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            {data.elements_by_level.length ? (
              <LevelDistributionChart items={data.elements_by_level} />
            ) : (
              <p className="py-16 text-center text-xs text-muted-foreground">No storey data available.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Top Materials</CardTitle>
              <CardDescription>Assigned IFC material layers across elements</CardDescription>
            </div>
            <Badge variant="secondary" className="technical-id">
              {data.materials.length} materials
            </Badge>
          </CardHeader>
          <CardContent>
            {data.materials.length ? (
              <ul className="space-y-2.5">
                {data.materials.slice(0, 7).map((mat, idx) => {
                  const pct = totalMaterialsCount ? (mat.element_count / totalMaterialsCount) * 100 : 0;
                  return (
                    <li key={mat.material} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="flex items-center gap-2 truncate font-medium text-foreground">
                          <span
                            className="size-2.5 shrink-0 rounded-sm"
                            style={{
                              backgroundColor: `hsl(var(--chart-${(idx % 6) + 1}))`,
                            }}
                            aria-hidden="true"
                          />
                          {mat.material}
                        </span>
                        <span className="metric-value text-muted-foreground">
                          {formatNumber(mat.element_count)}
                        </span>
                      </div>
                      <div className="h-1.5 overflow-hidden rounded bg-muted">
                        <div
                          className="h-full rounded bg-primary/80"
                          style={{ width: `${Math.min(100, pct * 2.2)}%` }}
                        />
                      </div>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <p className="py-16 text-center text-xs text-muted-foreground">
                No material associations extracted from IFC.
              </p>
            )}
          </CardContent>
        </Card>

        <RevisionDeltaCard versions={sortedVersions} />
      </section>

      {/* Recent Versions */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Recent Model Versions</CardTitle>
            <CardDescription>Submitted IFC revisions and asynchronous processing state</CardDescription>
          </div>
          <div className="flex items-center gap-2">
            <SelectVersionFilter
              versions={sortedVersions}
              value={selectedVersionId || ""}
              onChange={setSelectedVersion}
            />
            <Button asChild variant="outline" size="sm">
              <Link href="/versions">
                All Versions
                <ArrowRight className="size-3.5 rtl:-scale-x-100" aria-hidden="true" />
              </Link>
            </Button>
          </div>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-elevated">
                <TableHead className="ps-4">Version</TableHead>
                <TableHead>File</TableHead>
                <TableHead>Schema</TableHead>
                <TableHead>Source Application</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-end">Progress</TableHead>
                <TableHead className="pe-4 text-end">Uploaded</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {sortedVersions.map((v) => (
                <TableRow key={v.id}>
                  <TableCell className="ps-4 font-medium text-foreground">{v.version_label}</TableCell>
                  <TableCell className="technical-id text-muted-foreground">{v.file_name}</TableCell>
                  <TableCell>
                    {v.ifc_schema ? (
                      <Badge variant="outline" className="technical-id">
                        {v.ifc_schema}
                      </Badge>
                    ) : (
                      <span className="text-muted-foreground">—</span>
                    )}
                  </TableCell>
                  <TableCell className="text-muted-foreground">{v.source_application}</TableCell>
                  <TableCell>
                    <StatusBadge status={v.status} />
                  </TableCell>
                  <TableCell className="text-end metric-value">{Math.round(v.progress)}%</TableCell>
                  <TableCell className="pe-4 text-end text-muted-foreground">
                    {formatDateTime(v.uploaded_at)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {hasActiveJobs && (
        <div className="flex items-center gap-2 rounded border border-info/25 bg-info/10 px-3 py-2 text-xs text-info">
          <AlertTriangle className="size-3.5" aria-hidden="true" />
          IFC processing job in progress. This view refreshes automatically every 4 seconds.
        </div>
      )}
    </div>
  );
}

function MiniMetric({
  label,
  value,
  tone = "default",
}: {
  label: string;
  value: number;
  tone?: "default" | "warning" | "success";
}) {
  return (
    <div className="rounded-lg border border-border bg-surface px-3.5 py-2.5 shadow-surface">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div
        className={`metric-value mt-0.5 text-lg font-semibold ${
          tone === "warning"
            ? "text-warning"
            : tone === "success"
              ? "text-success"
              : "text-foreground"
        }`}
      >
        {formatNumber(value)}
      </div>
    </div>
  );
}

function SelectVersionFilter({
  versions,
  value,
  onChange,
}: {
  versions: { id: string; version_label: string; status: string }[];
  value: string;
  onChange: (id: string | null) => void;
}) {
  return (
    <select
      aria-label="Overview model version filter"
      value={value}
      onChange={(e) => onChange(e.target.value || null)}
      className="h-8 rounded border border-border bg-background px-2 text-xs text-foreground"
    >
      <option value="">All versions (latest processed)</option>
      {versions
        .filter((v) => v.status === "processed")
        .map((v) => (
          <option key={v.id} value={v.id}>
            {v.version_label}
          </option>
        ))}
    </select>
  );
}
