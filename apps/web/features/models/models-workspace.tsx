"use client";

import { useEffect, useMemo, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { Layers, X } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { DataTable } from "@/components/data-display/data-table";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { useElements, useProjectDetail, useProjectOverview } from "@/lib/api/hooks";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import type { ElementItem } from "@/lib/api/types";

export function ModelsWorkspace() {
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);

  const { data: overview } = useProjectOverview(selectedProjectId);
  const versionId = selectedVersionId || overview?.selected_version?.id || null;
  const { data: detail } = useProjectDetail(selectedProjectId);

  const [category, setCategory] = useState<string>("");
  const [level, setLevel] = useState<string>("");
  const [selectedElement, setSelectedElement] = useState<ElementItem | null>(null);

  useEffect(() => {
    setSelectedElement(null);
  }, [versionId]);

  const { data, isLoading, isError, refetch } = useElements(versionId, {
    category: category || undefined,
    level: level || undefined,
    limit: 500,
  });

  const columns = useMemo<ColumnDef<ElementItem, unknown>[]>(
    () => [
      {
        accessorKey: "category",
        header: "Category",
        cell: ({ row }) => <Badge variant="outline">{row.original.category}</Badge>,
      },
      {
        accessorKey: "name",
        header: "Element Name",
        cell: ({ row }) => (
          <span className="font-medium text-foreground">{row.original.name || "Unnamed element"}</span>
        ),
      },
      {
        accessorKey: "type_name",
        header: "Type",
        cell: ({ row }) => <span className="text-muted-foreground">{row.original.type_name || "—"}</span>,
      },
      {
        accessorKey: "level_name",
        header: "Level",
        cell: ({ row }) => <span className="text-muted-foreground">{row.original.level_name || "—"}</span>,
      },
      {
        accessorKey: "material_names",
        header: "Material",
        enableSorting: false,
        cell: ({ row }) => (
          <span className="text-xs text-muted-foreground">
            {row.original.material_names.length ? row.original.material_names.join(", ") : "—"}
          </span>
        ),
      },
      {
        accessorKey: "global_id",
        header: "GlobalId",
        cell: ({ row }) => <span className="technical-id text-muted-foreground">{row.original.global_id}</span>,
      },
    ],
    [],
  );

  const groupedProperties = useMemo(() => {
    if (!selectedElement) return [];
    const map = new Map<string, ElementItem["properties"]>();
    for (const prop of selectedElement.properties) {
      const list = map.get(prop.pset_name) || [];
      list.push(prop);
      map.set(prop.pset_name, list);
    }
    return Array.from(map.entries());
  }, [selectedElement]);

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Model Explorer</CardTitle>
            <CardDescription>
              {overview?.project_name || "Select a project"} ·{" "}
              {detail?.versions.find((v) => v.id === versionId)?.version_label || "Active version"}
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Select
              aria-label="Filter by category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="">All categories</option>
              {(overview?.elements_by_category || []).map((c) => (
                <option key={c.category} value={c.category}>
                  {c.category}
                </option>
              ))}
            </Select>
            <Select aria-label="Filter by level" value={level} onChange={(e) => setLevel(e.target.value)}>
              <option value="">All levels</option>
              {(overview?.elements_by_level || []).map((l) => (
                <option key={l.level} value={l.level}>
                  {l.level}
                </option>
              ))}
            </Select>
          </div>
        </CardHeader>
        <CardContent>
          {!versionId ? (
            <EmptyState
              icon={Layers}
              title="No processed model version selected"
              description="Upload and process an IFC model in Projects to inspect its elements and property sets."
            />
          ) : isError ? (
            <ErrorState onRetry={() => refetch()} />
          ) : isLoading ? (
            <p className="py-8 text-center text-xs text-muted-foreground">Loading model elements…</p>
          ) : (
            <div className="space-y-2">
              <p className="text-xs text-muted-foreground">
                Click any row to inspect its IFC property sets and quantity sets. Showing up to 500 filtered elements.
              </p>
              <DataTable
                columns={columns}
                data={data?.items || []}
                searchPlaceholder="Search name, type, GlobalId…"
                pageSize={15}
                onRowClick={setSelectedElement}
              />
            </div>
          )}
        </CardContent>
      </Card>

      {selectedElement && (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>{selectedElement.name || selectedElement.ifc_entity_type}</CardTitle>
              <CardDescription className="technical-id">
                {selectedElement.global_id} · {selectedElement.ifc_entity_type} · {selectedElement.category}
              </CardDescription>
            </div>
            <Button
              variant="ghost"
              size="icon"
              aria-label="Close element properties"
              onClick={() => setSelectedElement(null)}
            >
              <X className="size-4" aria-hidden="true" />
            </Button>
          </CardHeader>
          <CardContent>
            {groupedProperties.length === 0 ? (
              <p className="text-xs text-muted-foreground">No property sets attached to this element.</p>
            ) : (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
                {groupedProperties.map(([psetName, props]) => (
                  <div key={psetName} className="rounded border border-border bg-elevated p-3">
                    <h4 className="technical-id mb-2 font-semibold text-primary">{psetName}</h4>
                    <dl className="space-y-1.5 text-xs">
                      {props.map((p, i) => (
                        <div key={`${p.name}-${i}`} className="flex items-baseline justify-between gap-3">
                          <dt className="text-muted-foreground">{p.name}</dt>
                          <dd className="metric-value text-end font-medium text-foreground">
                            {p.value === null || p.value === undefined ? "—" : String(p.value)}
                          </dd>
                        </div>
                      ))}
                    </dl>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
