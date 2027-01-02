"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { ArrowRight, ArrowUpRight, GitCompareArrows, Minus, Plus, RefreshCw, Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Select } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { CopyId } from "@/components/data-display/copy-id-button";
import { DataTable } from "@/components/data-display/data-table";
import { KpiCard } from "@/components/data-display/kpi-card";
import { StatusBadge } from "@/components/data-display/status-badge";
import { EmptyState } from "@/components/feedback/empty-state";
import { useCompareVersions, useProcessVersion, useProjectDetail } from "@/lib/api/hooks";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import type { ElementChange } from "@/lib/api/types";
import { downloadCsv } from "@/lib/utils/csv";
import { formatBytes, formatDateTime } from "@/lib/utils/format";

export function VersionsWorkspace() {
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);
  const { data: detail } = useProjectDetail(selectedProjectId);
  const processVersion = useProcessVersion(selectedProjectId);

  const versions = useMemo(
    () =>
      [...(detail?.versions || [])].sort(
        (a, b) => new Date(b.uploaded_at).getTime() - new Date(a.uploaded_at).getTime(),
      ),
    [detail?.versions],
  );

  const processed = versions.filter((v) => v.status === "processed");
  const [baseId, setBaseId] = useState<string>("");
  const [targetId, setTargetId] = useState<string>("");

  const defaultTarget =
    (selectedVersionId && processed.some((v) => v.id === selectedVersionId)
      ? selectedVersionId
      : processed[0]?.id) || "";
  const defaultBase =
    processed.find((v) => v.id !== defaultTarget)?.id || processed[0]?.id || "";

  const effectiveBase = baseId || defaultBase;
  const effectiveTarget = targetId || defaultTarget;

  const {
    data: comparison,
    isLoading: comparing,
    isError: compareIsError,
    error: compareError,
  } = useCompareVersions(effectiveBase || null, effectiveTarget || null);

  const columns = useMemo<ColumnDef<ElementChange, unknown>[]>(
    () => [
      {
        accessorKey: "change_type",
        header: "Change",
        cell: ({ row }) => <StatusBadge status={row.original.change_type} />,
      },
      {
        accessorKey: "category",
        header: "Category",
        cell: ({ row }) => (
          <Badge variant="outline">{row.original.category || "Uncategorized"}</Badge>
        ),
      },
      {
        accessorKey: "global_id",
        header: "Element GlobalId",
        cell: ({ row }) => (
          <div className="flex items-center gap-2">
            <CopyId value={row.original.global_id} />
            {row.original.change_type !== "removed" && (
              <Link
                href={`/models?element=${encodeURIComponent(row.original.global_id)}`}
                className="inline-flex items-center gap-0.5 text-xs font-medium text-primary hover:underline"
                title="Inspect element in Model Explorer"
              >
                Inspect
                <ArrowUpRight className="size-3" aria-hidden="true" />
              </Link>
            )}
          </div>
        ),
      },
      {
        accessorKey: "changed_fields",
        header: "Changed Fields & Values",
        cell: ({ row }) => {
          const diffs = row.original.field_diffs;
          if (diffs && diffs.length > 0) {
            return (
              <div className="space-y-1">
                {diffs.slice(0, 4).map((d) => (
                  <div key={d.field} className="flex flex-wrap items-center gap-1.5 text-[11px]">
                    <Badge variant="secondary" className="technical-id">
                      {d.field}
                    </Badge>
                    <span className="text-muted-foreground line-through">
                      {d.old_value ?? "—"}
                    </span>
                    <ArrowRight className="size-3 text-muted-foreground" aria-hidden="true" />
                    <span className="font-medium text-foreground">{d.new_value ?? "—"}</span>
                  </div>
                ))}
                {diffs.length > 4 && (
                  <span className="text-[11px] text-muted-foreground">
                    +{diffs.length - 4} more field{diffs.length - 4 === 1 ? "" : "s"}
                  </span>
                )}
              </div>
            );
          }
          if (row.original.changed_fields.length) {
            return (
              <div className="flex flex-wrap gap-1">
                {row.original.changed_fields.map((f) => (
                  <Badge key={f} variant="secondary" className="technical-id">
                    {f}
                  </Badge>
                ))}
              </div>
            );
          }
          return <span className="text-muted-foreground">—</span>;
        },
      },
    ],
    [],
  );

  function handleExportCsv() {
    downloadCsv(
      "reka-revision-comparison.csv",
      ["Change", "Category", "GlobalId", "Changed Fields"],
      (comparison?.changes || []).map((c) => [
        c.change_type,
        c.category || "",
        c.global_id,
        c.field_diffs?.length
          ? c.field_diffs.map((d) => `${d.field}: ${d.old_value ?? ""} -> ${d.new_value ?? ""}`).join("; ")
          : c.changed_fields.join("; "),
      ]),
    );
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Revision Comparison</CardTitle>
            <CardDescription>Compare elements by IFC GlobalId across two processed versions</CardDescription>
          </div>
          <GitCompareArrows className="size-4 text-primary" aria-hidden="true" />
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground">Base:</span>
              <Select aria-label="Base version" value={effectiveBase} onChange={(e) => setBaseId(e.target.value)}>
                {processed.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.version_label}
                  </option>
                ))}
              </Select>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground">Target:</span>
              <Select
                aria-label="Target version"
                value={effectiveTarget}
                onChange={(e) => setTargetId(e.target.value)}
              >
                {processed.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.version_label}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          {processed.length < 2 ? (
            <EmptyState
              icon={GitCompareArrows}
              title="Two processed versions required"
              description="Upload another revision of the same source model to unlock revision comparison."
            />
          ) : effectiveBase === effectiveTarget ? (
            <p className="text-xs text-muted-foreground">Choose two different versions to compare.</p>
          ) : (
            <>
              {comparison && (
                <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
                  <KpiCard label="Added Elements" value={comparison.added_count} icon={Plus} accent="success" />
                  <KpiCard label="Removed Elements" value={comparison.removed_count} icon={Trash2} accent="warning" />
                  <KpiCard label="Modified Elements" value={comparison.changed_count} icon={RefreshCw} accent="info" />
                  <KpiCard label="Unchanged" value={comparison.unchanged_count} icon={Minus} accent="neutral" />
                </div>
              )}
              {comparing ? (
                <p className="text-xs text-muted-foreground">Comparing versions…</p>
              ) : compareIsError ? (
                <p
                  role="alert"
                  className="rounded-md border border-status-error/30 bg-status-error/10 px-3 py-2 text-xs text-status-error"
                >
                  {compareError instanceof Error ? compareError.message : "Failed to compare versions"}
                </p>
              ) : (
                comparison && (
                  <DataTable
                    columns={columns}
                    data={comparison.changes}
                    searchPlaceholder="Filter GlobalId or changed field…"
                    pageSize={15}
                    onExportCsv={handleExportCsv}
                  />
                )
              )}
            </>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Version History</CardTitle>
            <CardDescription>All uploaded revisions and background processing states</CardDescription>
          </div>
        </CardHeader>
        <CardContent className="p-0">
          {processVersion.isError && (
            <div className="px-4 pt-4">
              <p
                role="alert"
                className="rounded-md border border-status-error/30 bg-status-error/10 px-3 py-2 text-xs text-status-error"
              >
                {processVersion.error instanceof Error
                  ? processVersion.error.message
                  : "Failed to start processing"}
              </p>
            </div>
          )}
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-elevated">
                  <TableHead className="ps-4">Version Label</TableHead>
                  <TableHead>File</TableHead>
                  <TableHead>Size</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="w-36">Progress</TableHead>
                  <TableHead>Uploaded</TableHead>
                  <TableHead className="pe-4 text-end">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {versions.map((v) => (
                  <TableRow key={v.id}>
                    <TableCell className="ps-4 font-medium text-foreground">{v.version_label}</TableCell>
                    <TableCell className="technical-id text-muted-foreground">{v.file_name}</TableCell>
                    <TableCell className="text-muted-foreground">{formatBytes(v.file_size_bytes)}</TableCell>
                    <TableCell>
                      <StatusBadge status={v.status} />
                    </TableCell>
                    <TableCell>
                      <div className="space-y-1">
                        <Progress value={v.progress} />
                        <span className="metric-value text-[11px] text-muted-foreground">{v.progress}%</span>
                      </div>
                    </TableCell>
                    <TableCell className="text-xs text-muted-foreground">{formatDateTime(v.uploaded_at)}</TableCell>
                    <TableCell className="pe-4 text-end">
                      {(v.status === "queued" || v.status === "failed") && (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={processVersion.isPending}
                          onClick={() => processVersion.mutate(v.id)}
                        >
                          Process
                        </Button>
                      )}
                      {v.processing_error && (
                        <p className="mt-1 max-w-xs text-end text-[11px] text-status-error">{v.processing_error}</p>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
