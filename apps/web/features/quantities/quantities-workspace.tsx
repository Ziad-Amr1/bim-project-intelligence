"use client";

import { useMemo, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { Box, Hash, MoveHorizontal, Ruler } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { CopyId } from "@/components/data-display/copy-id-button";
import { DataTable } from "@/components/data-display/data-table";
import { KpiCard } from "@/components/data-display/kpi-card";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { useProjectOverview, useQuantities } from "@/lib/api/hooks";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import type { QuantityItem } from "@/lib/api/types";
import { downloadCsv } from "@/lib/utils/csv";
import { formatNumber } from "@/lib/utils/format";

interface CategoryQuantitySummary {
  category: string;
  items: number;
  area: number;
  volume: number;
  length: number;
}

export function QuantitiesWorkspace() {
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);
  const { data: overview } = useProjectOverview(selectedProjectId, selectedVersionId);
  const versionId = selectedVersionId || overview?.selected_version?.id || null;

  const [categoryFilter, setCategoryFilter] = useState<string>("");
  const [viewMode, setViewMode] = useState<string>("items");

  const { data, isLoading, isError, refetch } = useQuantities(versionId, {
    category: categoryFilter || undefined,
  });

  const itemColumns = useMemo<ColumnDef<QuantityItem, unknown>[]>(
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
        meta: { align: "end" },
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
        cell: ({ row }) => <CopyId value={row.original.element_global_id} />,
      },
    ],
    [],
  );

  const summaryRows = useMemo<CategoryQuantitySummary[]>(() => {
    const map = new Map<string, CategoryQuantitySummary>();
    for (const q of data?.items || []) {
      const entry = map.get(q.element_category) || {
        category: q.element_category,
        items: 0,
        area: 0,
        volume: 0,
        length: 0,
      };
      entry.items += 1;
      if (q.kind === "area") entry.area += q.value;
      if (q.kind === "volume") entry.volume += q.value;
      if (q.kind === "length") entry.length += q.value;
      map.set(q.element_category, entry);
    }
    return Array.from(map.values()).sort((a, b) => b.area + b.volume - (a.area + a.volume));
  }, [data?.items]);

  const summaryColumns = useMemo<ColumnDef<CategoryQuantitySummary, unknown>[]>(
    () => [
      {
        accessorKey: "category",
        header: "Category",
        cell: ({ row }) => <Badge variant="outline">{row.original.category}</Badge>,
      },
      {
        accessorKey: "items",
        header: "QTO Entries",
        meta: { align: "end" },
        cell: ({ row }) => <span className="metric-value">{formatNumber(row.original.items)}</span>,
      },
      {
        accessorKey: "area",
        header: "Total Area (m²)",
        meta: { align: "end" },
        cell: ({ row }) => (
          <span className="metric-value font-medium text-foreground">
            {row.original.area > 0 ? formatNumber(row.original.area, 2) : "—"}
          </span>
        ),
      },
      {
        accessorKey: "volume",
        header: "Total Volume (m³)",
        meta: { align: "end" },
        cell: ({ row }) => (
          <span className="metric-value font-medium text-foreground">
            {row.original.volume > 0 ? formatNumber(row.original.volume, 2) : "—"}
          </span>
        ),
      },
      {
        accessorKey: "length",
        header: "Total Length (m)",
        meta: { align: "end" },
        cell: ({ row }) => (
          <span className="metric-value font-medium text-foreground">
            {row.original.length > 0 ? formatNumber(row.original.length, 2) : "—"}
          </span>
        ),
      },
    ],
    [],
  );

  const totals = data?.totals_by_kind || {};

  function handleExportCsv() {
    if (viewMode === "summary") {
      downloadCsv(
        "reka-quantities-summary.csv",
        ["Category", "Entries", "Total Area (m2)", "Total Volume (m3)", "Total Length (m)"],
        summaryRows.map((r) => [r.category, r.items, r.area.toFixed(3), r.volume.toFixed(3), r.length.toFixed(3)]),
      );
      return;
    }
    downloadCsv(
      "reka-quantities.csv",
      ["Category", "Quantity", "Kind", "Value", "Unit", "Quantity Set", "Element GlobalId"],
      (data?.items || []).map((q) => [
        q.element_category,
        q.name,
        q.kind,
        q.value,
        q.unit,
        q.qset_name || "",
        q.element_global_id,
      ]),
    );
  }

  return (
    <div className="space-y-4">
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard label="Total Area" value={formatNumber(totals.area || 0, 1)} unit="m²" icon={Ruler} accent="primary" />
        <KpiCard label="Total Volume" value={formatNumber(totals.volume || 0, 1)} unit="m³" icon={Box} accent="info" />
        <KpiCard label="Total Length" value={formatNumber(totals.length || 0, 1)} unit="m" icon={MoveHorizontal} accent="success" />
        <KpiCard
          label="Quantity Items"
          value={formatNumber(data?.total_items || 0)}
          icon={Hash}
          accent="neutral"
          hint="Traceable IFC QTO entries"
        />
      </section>

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Quantity Takeoff</CardTitle>
            <CardDescription>
              Extracted from IFC quantity sets with normalized SI units (m, m², m³)
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Select
              aria-label="Filter quantities by category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
            >
              <option value="">All categories</option>
              {(overview?.elements_by_category || []).map((c) => (
                <option key={c.category} value={c.category}>
                  {c.category}
                </option>
              ))}
            </Select>
            <Tabs value={viewMode} onValueChange={setViewMode}>
              <TabsList>
                <TabsTrigger value="items">By Element</TabsTrigger>
                <TabsTrigger value="summary">By Category</TabsTrigger>
              </TabsList>
            </Tabs>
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
          ) : viewMode === "summary" ? (
            <DataTable
              columns={summaryColumns}
              data={summaryRows}
              searchPlaceholder="Filter category…"
              pageSize={15}
              onExportCsv={handleExportCsv}
            />
          ) : (
            <DataTable
              columns={itemColumns}
              data={data?.items || []}
              searchPlaceholder="Filter quantity, category, GlobalId…"
              pageSize={15}
              onExportCsv={handleExportCsv}
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
