"use client";

import { useEffect, useMemo, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { ChevronLeft, ChevronRight, Download, Layers, Search } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { CopyId } from "@/components/data-display/copy-id-button";
import { DataTable } from "@/components/data-display/data-table";
import { ElementInspectorDrawer } from "@/components/data-display/element-inspector-drawer";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { useElements, useProjectDetail, useProjectOverview } from "@/lib/api/hooks";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import type { ElementItem } from "@/lib/api/types";
import { downloadCsv } from "@/lib/utils/csv";

const SERVER_PAGE_SIZE = 50;

export function ModelsWorkspace() {
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);

  const { data: overview } = useProjectOverview(selectedProjectId, selectedVersionId);
  const versionId = selectedVersionId || overview?.selected_version?.id || null;
  const { data: detail } = useProjectDetail(selectedProjectId);

  const [category, setCategory] = useState<string>("");
  const [level, setLevel] = useState<string>("");
  const [searchInput, setSearchInput] = useState<string>("");
  const [debouncedSearch, setDebouncedSearch] = useState<string>("");
  const [pageIndex, setPageIndex] = useState<number>(0);
  const [selectedElement, setSelectedElement] = useState<ElementItem | null>(null);
  const [pendingDeepLinkId, setPendingDeepLinkId] = useState<string | null>(null);

  // Support deep links like /models?element=<GlobalId> from Quality & Versions
  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const elementParam = params.get("element");
    if (elementParam) {
      setSearchInput(elementParam);
      setDebouncedSearch(elementParam);
      setPendingDeepLinkId(elementParam);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPageIndex(0);
    }, 250);
    return () => clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    setSelectedElement(null);
    setPageIndex(0);
  }, [versionId]);

  const { data, isLoading, isError, refetch } = useElements(versionId, {
    category: category || undefined,
    level: level || undefined,
    search: debouncedSearch || undefined,
    limit: SERVER_PAGE_SIZE,
    offset: pageIndex * SERVER_PAGE_SIZE,
  });

  // Auto-open inspector drawer when navigated via ?element=<GlobalId>
  useEffect(() => {
    if (!pendingDeepLinkId || !data?.items?.length) return;
    const match = data.items.find(
      (item) => item.global_id.toLowerCase() === pendingDeepLinkId.toLowerCase(),
    );
    if (match) {
      setSelectedElement(match);
      setPendingDeepLinkId(null);
    }
  }, [data?.items, pendingDeepLinkId]);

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
        cell: ({ row }) => <CopyId value={row.original.global_id} />,
      },
    ],
    [],
  );

  const totalElements = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(totalElements / SERVER_PAGE_SIZE));
  const versionLabel =
    detail?.versions.find((v) => v.id === versionId)?.version_label || "Active version";

  function handleExportCsv() {
    const items = data?.items || [];
    downloadCsv(
      `reka-elements-${versionLabel.replace(/\s+/g, "-").toLowerCase()}.csv`,
      ["Category", "Element Name", "IFC Type", "Type", "Level", "Materials", "GlobalId"],
      items.map((e) => [
        e.category,
        e.name || "",
        e.ifc_entity_type,
        e.type_name || "",
        e.level_name || "",
        e.material_names.join("; "),
        e.global_id,
      ]),
    );
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Model Explorer</CardTitle>
            <CardDescription>
              {overview?.project_name || "Select a project"} · {versionLabel}
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Select
              aria-label="Filter by category"
              value={category}
              onChange={(e) => {
                setCategory(e.target.value);
                setPageIndex(0);
              }}
            >
              <option value="">All categories</option>
              {(overview?.elements_by_category || []).map((c) => (
                <option key={c.category} value={c.category}>
                  {c.category} ({c.count})
                </option>
              ))}
            </Select>
            <Select
              aria-label="Filter by level"
              value={level}
              onChange={(e) => {
                setLevel(e.target.value);
                setPageIndex(0);
              }}
            >
              <option value="">All levels</option>
              {(overview?.elements_by_level || []).map((l) => (
                <option key={l.level} value={l.level}>
                  {l.level} ({l.count})
                </option>
              ))}
            </Select>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          {!versionId ? (
            <EmptyState
              icon={Layers}
              title="No processed model version selected"
              description="Upload and process an IFC model in Projects to inspect its elements and property sets."
            />
          ) : isError ? (
            <ErrorState onRetry={() => refetch()} />
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="relative w-full min-w-[220px] sm:w-80">
                  <Search
                    className="pointer-events-none absolute start-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground"
                    aria-hidden="true"
                  />
                  <Input
                    value={searchInput}
                    onChange={(e) => setSearchInput(e.target.value)}
                    placeholder="Search all elements by name, type, GlobalId…"
                    aria-label="Search elements"
                    className="ps-8"
                  />
                </div>
                <div className="flex items-center gap-2.5">
                  <span className="text-xs text-muted-foreground tabular-nums">
                    {totalElements.toLocaleString("en-US")}{" "}
                    {totalElements === 1 ? "element" : "elements"}
                  </span>
                  {(data?.items?.length || 0) > 0 && (
                    <Button variant="outline" size="sm" onClick={handleExportCsv}>
                      <Download className="size-3.5" aria-hidden="true" />
                      Export CSV
                    </Button>
                  )}
                </div>
              </div>

              <p className="text-xs text-muted-foreground">
                Click any row to open the IFC property inspector drawer.
              </p>

              {isLoading ? (
                <p className="py-8 text-center text-xs text-muted-foreground">Loading model elements…</p>
              ) : (
                <>
                  <DataTable
                    columns={columns}
                    data={data?.items || []}
                    enableSearch={false}
                    pageSize={SERVER_PAGE_SIZE}
                    onRowClick={setSelectedElement}
                    isRowSelected={(row) => selectedElement?.id === row.id}
                  />
                  {totalPages > 1 && (
                    <div className="flex items-center justify-between border-t border-border pt-3 text-xs text-muted-foreground">
                      <span className="tabular-nums">
                        Server page {pageIndex + 1} of {totalPages} (showing{" "}
                        {pageIndex * SERVER_PAGE_SIZE + 1}–
                        {Math.min((pageIndex + 1) * SERVER_PAGE_SIZE, totalElements)} of{" "}
                        {totalElements.toLocaleString("en-US")})
                      </span>
                      <div className="flex items-center gap-2">
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={pageIndex === 0}
                          onClick={() => setPageIndex((p) => Math.max(0, p - 1))}
                        >
                          <ChevronLeft className="size-3.5 rtl:-scale-x-100" aria-hidden="true" />
                          Previous {SERVER_PAGE_SIZE}
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={pageIndex + 1 >= totalPages}
                          onClick={() => setPageIndex((p) => Math.min(totalPages - 1, p + 1))}
                        >
                          Next {SERVER_PAGE_SIZE}
                          <ChevronRight className="size-3.5 rtl:-scale-x-100" aria-hidden="true" />
                        </Button>
                      </div>
                    </div>
                  )}
                </>
              )}
            </>
          )}
        </CardContent>
      </Card>

      <ElementInspectorDrawer
        element={selectedElement}
        open={Boolean(selectedElement)}
        onOpenChange={(open) => {
          if (!open) setSelectedElement(null);
        }}
      />
    </div>
  );
}
