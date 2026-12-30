"use client";

import { useMemo } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { Ruler } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/data-display/data-table";
import { KpiCard } from "@/components/data-display/kpi-card";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { useProjectOverview, useQuantities } from "@/lib/api/hooks";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import type { QuantityItem } from "@/lib/api/types";
import { formatNumber } from "@/lib/utils/format";

export function QuantitiesWorkspace() {
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);
  const { data: overview } = useProjectOverview(selectedProjectId);
  const versionId = selectedVersionId || overview?.selected_version?.id || null;

  const { data, isLoading, isError, refetch } = useQuantities(versionId);

  const columns = useMemo<ColumnDef<QuantityItem, unknown>[]>(
    () => [
      {
        accessorKey: "element_category",
        header: "Category",
        cell: ({ row }) => <Badge variant="outline">{row.original.element_category}</Badge>,
      },
      {
        accessorKey: "name",
        header: "Quantity",
        cell: ({ row }) => <span className="font-medium text-foreground">{row.original.name}</span>,
      },
      {
        accessorKey: "value",
        header: "Value",
        cell: ({ row }) => (
          <span className="font-semibold text-foreground">{formatNumber(row.original.value, 3)}</span>
        ),
      },
      {
        accessorKey: "unit",
        header: "Unit",
        cell: ({ row }) => <span className="technical-id text-muted-foreground">{row.original.unit}</span>,
      },
      {
        accessorKey: "qset_name",
        header: "Quantity Set",
        cell: ({ row }) => <span className="technical-id text-muted-foreground">{row.original.qset_name || "—"}</span>,
      },
      {
        accessorKey: "element_global_id",
        header: "Element GlobalId",
        cell: ({ row }) => <span className="technical-id text-muted-foreground">{row.original.element_global_id}</span>,
      },
    ],
    [],
  );

  const totals = data?.totals_by_kind || {};

  return (
    <div className="space-y-4">
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard label="Total Area" value={formatNumber(totals.area || 0, 1)} unit="m²" icon={Ruler} accent="primary" />
        <KpiCard label="Total Volume" value={formatNumber(totals.volume || 0, 1)} unit="m³" accent="info" />
        <KpiCard label="Total Length" value={formatNumber(totals.length || 0, 1)} unit="m" accent="success" />
        <KpiCard label="Quantity Items" value={formatNumber(data?.total_items || 0)} hint="Traceable IFC QTO entries" />
      </section>

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Quantity Takeoff Table</CardTitle>
            <CardDescription>
              Extracted from IFC quantity sets with normalized canonical units (m, m2, m3)
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          {!versionId ? (
            <EmptyState
              icon={Ruler}
              title="No model version available"
              description="Upload an IFC model to extract quantities."
            />
          ) : isError ? (
            <ErrorState onRetry={() => refetch()} />
          ) : isLoading ? (
            <p className="text-xs text-muted-foreground">Loading quantities…</p>
          ) : (
            <DataTable
              columns={columns}
              data={data?.items || []}
              searchPlaceholder="Filter quantity, category, GlobalId…"
              pageSize={15}
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
