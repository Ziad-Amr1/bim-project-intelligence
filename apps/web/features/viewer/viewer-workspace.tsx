"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  ArrowUpRight,
  Box,
  Building2,
  Crosshair,
  Info,
  MapPinOff,
  RotateCcw,
} from "lucide-react";
import type { Data, Layout, PlotMouseEvent } from "plotly.js";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ThemedPlot, usePlotTheme } from "@/components/charts/themed-plot";
import { CopyId } from "@/components/data-display/copy-id-button";
import { StatusBadge } from "@/components/data-display/status-badge";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { useProjectOverview, useProjects, useSpatialIssues } from "@/lib/api/hooks";
import type { SpatialIssueItem, SpatialLocation } from "@/lib/api/types";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import { cn } from "@/lib/utils/cn";

function boxMeshTrace(spatial: SpatialLocation, color: string, name: string): Data | null {
  if (
    spatial.min_x === null ||
    spatial.min_y === null ||
    spatial.min_z === null ||
    spatial.max_x === null ||
    spatial.max_y === null ||
    spatial.max_z === null
  ) {
    return null;
  }
  const { min_x: x0, min_y: y0, min_z: z0, max_x: x1, max_y: y1, max_z: z1 } = spatial;
  return {
    type: "mesh3d",
    name,
    x: [x0, x1, x1, x0, x0, x1, x1, x0],
    y: [y0, y0, y1, y1, y0, y0, y1, y1],
    z: [z0, z0, z0, z0, z1, z1, z1, z1],
    i: [7, 0, 0, 0, 4, 4, 6, 6, 4, 0, 3, 2],
    j: [3, 4, 1, 2, 5, 6, 5, 2, 0, 1, 6, 3],
    k: [0, 7, 2, 3, 6, 7, 1, 1, 5, 5, 7, 6],
    color,
    opacity: 0.45,
    hoverinfo: "skip",
    showlegend: false,
  } as unknown as Data;
}

export function ViewerWorkspace() {
  const { data: projects, isLoading: projectsLoading } = useProjects();
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);
  const { data: overview } = useProjectOverview(selectedProjectId, selectedVersionId);
  const versionId = selectedVersionId || overview?.selected_version?.id || null;

  const { data, isLoading, isError, refetch } = useSpatialIssues(versionId);
  const theme = usePlotTheme();

  const [severityFilter, setSeverityFilter] = useState<string>("all");
  const [levelFilter, setLevelFilter] = useState<string>("");
  const [listTab, setListTab] = useState<string>("located");
  const [selectedIssueId, setSelectedIssueId] = useState<string | null>(null);
  const [cameraFocus, setCameraFocus] = useState<{
    center: { x: number; y: number; z: number };
    eye: { x: number; y: number; z: number };
  } | null>(null);
  const [cameraRevision, setCameraRevision] = useState(0);

  // Support deep link /viewer?issue=<finding_id>
  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const issueParam = params.get("issue");
    if (issueParam) {
      setSelectedIssueId(issueParam);
    }
  }, []);

  useEffect(() => {
    setSelectedIssueId(null);
    setCameraFocus(null);
  }, [versionId]);

  const locatedIssues = useMemo(() => data?.located_issues || [], [data?.located_issues]);
  const unlocatedIssues = useMemo(() => data?.unlocated_issues || [], [data?.unlocated_issues]);
  const spatialElements = useMemo(() => data?.elements || [], [data?.elements]);

  const filteredLocated = useMemo(
    () =>
      locatedIssues.filter((item) => {
        if (severityFilter !== "all" && item.severity !== severityFilter) return false;
        if (levelFilter && (item.level_name || "Unassigned") !== levelFilter) return false;
        return true;
      }),
    [locatedIssues, severityFilter, levelFilter],
  );

  const filteredUnlocated = useMemo(
    () =>
      unlocatedIssues.filter((item) => {
        if (severityFilter !== "all" && item.severity !== severityFilter) return false;
        if (levelFilter && (item.level_name || "Unassigned") !== levelFilter) return false;
        return true;
      }),
    [unlocatedIssues, severityFilter, levelFilter],
  );

  const selectedIssue: SpatialIssueItem | null = useMemo(() => {
    if (!selectedIssueId) return null;
    return (
      locatedIssues.find((i) => i.finding_id === selectedIssueId) ||
      unlocatedIssues.find((i) => i.finding_id === selectedIssueId) ||
      null
    );
  }, [selectedIssueId, locatedIssues, unlocatedIssues]);

  // Compute scene bounding box for accurate normalized camera targeting
  const sceneBounds = useMemo(() => {
    const pts = [
      ...spatialElements.map((e) => e.spatial),
      ...locatedIssues.map((i) => i.spatial).filter((s): s is SpatialLocation => Boolean(s)),
    ];
    if (pts.length === 0) {
      return { minX: 0, maxX: 10, minY: 0, maxY: 10, minZ: 0, maxZ: 10 };
    }
    let minX = Infinity,
      maxX = -Infinity,
      minY = Infinity,
      maxY = -Infinity,
      minZ = Infinity,
      maxZ = -Infinity;
    for (const p of pts) {
      minX = Math.min(minX, p.min_x ?? p.x);
      maxX = Math.max(maxX, p.max_x ?? p.x);
      minY = Math.min(minY, p.min_y ?? p.y);
      maxY = Math.max(maxY, p.max_y ?? p.y);
      minZ = Math.min(minZ, p.min_z ?? p.z);
      maxZ = Math.max(maxZ, p.max_z ?? p.z);
    }
    return {
      minX,
      maxX: maxX === minX ? minX + 1 : maxX,
      minY,
      maxY: maxY === minY ? minY + 1 : maxY,
      minZ,
      maxZ: maxZ === minZ ? minZ + 1 : maxZ,
    };
  }, [spatialElements, locatedIssues]);

  function focusOnIssue(issue: SpatialIssueItem) {
    setSelectedIssueId(issue.finding_id);
    if (!issue.spatial) return;
    const { minX, maxX, minY, maxY, minZ, maxZ } = sceneBounds;
    const nx = ((issue.spatial.x - minX) / (maxX - minX) - 0.5) * 1.4;
    const ny = ((issue.spatial.y - minY) / (maxY - minY) - 0.5) * 1.4;
    const nz = ((issue.spatial.z - minZ) / (maxZ - minZ) - 0.5) * 1.4;
    setCameraFocus({
      center: { x: nx, y: ny, z: nz },
      eye: { x: nx + 0.65, y: ny - 0.75, z: nz + 0.45 },
    });
    setCameraRevision((r) => r + 1);
  }

  function resetCamera() {
    setCameraFocus(null);
    setCameraRevision((r) => r + 1);
  }

  // Focus camera automatically when deep-linked via ?issue=...
  useEffect(() => {
    if (selectedIssue && selectedIssue.spatial && !cameraFocus) {
      focusOnIssue(selectedIssue);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedIssue?.finding_id]);

  const levels = useMemo(() => {
    const set = new Set<string>();
    for (const el of spatialElements) {
      set.add(el.level_name || "Unassigned");
    }
    for (const issue of [...locatedIssues, ...unlocatedIssues]) {
      if (issue.level_name) set.add(issue.level_name);
    }
    return Array.from(set).sort();
  }, [spatialElements, locatedIssues, unlocatedIssues]);

  const plotData = useMemo<Data[]>(() => {
    const traces: Data[] = [];

    const visibleElements = levelFilter
      ? spatialElements.filter((e) => (e.level_name || "Unassigned") === levelFilter)
      : spatialElements;

    if (visibleElements.length > 0) {
      traces.push({
        type: "scatter3d",
        mode: "markers",
        name: "Model Elements",
        x: visibleElements.map((e) => e.spatial.x),
        y: visibleElements.map((e) => e.spatial.y),
        z: visibleElements.map((e) => e.spatial.z),
        text: visibleElements.map(
          (e) =>
            `<b>${e.name || e.category}</b><br>${e.category} · ${e.level_name || "Unassigned"}<br>XYZ: (${e.spatial.x.toFixed(1)}, ${e.spatial.y.toFixed(1)}, ${e.spatial.z.toFixed(1)}) m`,
        ),
        hovertemplate: "%{text}<extra></extra>",
        marker: {
          size: 3.5,
          color: theme?.mutedColor || "#8C86A8",
          opacity: 0.38,
        },
      } as Data);
    }

    const severityGroups: Array<{
      key: string;
      name: string;
      color: string;
      symbol: string;
      size: number;
    }> = [
      { key: "error", name: "Errors", color: "#F87171", symbol: "diamond", size: 9 },
      { key: "warning", name: "Warnings", color: "#FBBF24", symbol: "circle", size: 7.5 },
      { key: "info", name: "Info", color: "#38BDF8", symbol: "square", size: 6.5 },
    ];

    for (const grp of severityGroups) {
      const items = filteredLocated.filter((i) => i.severity === grp.key && i.spatial);
      if (items.length === 0) continue;
      traces.push({
        type: "scatter3d",
        mode: "markers",
        name: `${grp.name} (${items.length})`,
        x: items.map((i) => i.spatial!.x),
        y: items.map((i) => i.spatial!.y),
        z: items.map((i) => i.spatial!.z),
        customdata: items.map((i) => i.finding_id),
        text: items.map(
          (i) =>
            `<b>[${i.severity.toUpperCase()}] ${i.rule_id}</b><br>${i.message}<br>${i.element_name || i.element_global_id || ""}<br>XYZ: (${i.spatial!.x.toFixed(2)}, ${i.spatial!.y.toFixed(2)}, ${i.spatial!.z.toFixed(2)}) m`,
        ),
        hovertemplate: "%{text}<extra></extra>",
        marker: {
          size: grp.size,
          color: grp.color,
          symbol: grp.symbol,
          opacity: 0.95,
          line: { color: "#110F1C", width: 1.2 },
        },
      } as Data);
    }

    // Selected issue highlight marker + real bounding box mesh
    if (selectedIssue?.spatial) {
      const hlColor =
        selectedIssue.severity === "error"
          ? "#EF4444"
          : selectedIssue.severity === "warning"
            ? "#F59E0B"
            : "#8B5CF6";
      const mesh = boxMeshTrace(selectedIssue.spatial, hlColor, "Selected Element Bounds");
      if (mesh) traces.push(mesh);
      traces.push({
        type: "scatter3d",
        mode: "markers",
        name: "Selected Issue",
        x: [selectedIssue.spatial.x],
        y: [selectedIssue.spatial.y],
        z: [selectedIssue.spatial.z],
        marker: {
          size: 13,
          color: hlColor,
          symbol: "diamond",
          line: { color: "#FFFFFF", width: 2.5 },
        },
        hoverinfo: "skip",
        showlegend: false,
      } as Data);
    }

    return traces;
  }, [spatialElements, filteredLocated, levelFilter, selectedIssue, theme?.mutedColor]);

  function handlePlotClick(event: Readonly<PlotMouseEvent>) {
    const pt = event.points?.[0] as { customdata?: unknown } | undefined;
    if (pt && typeof pt.customdata === "string") {
      const found = locatedIssues.find((i) => i.finding_id === pt.customdata);
      if (found) focusOnIssue(found);
    }
  }

  if (!projectsLoading && (!projects || projects.length === 0)) {
    return (
      <EmptyState
        icon={Building2}
        title="No projects available"
        description="Create a project and upload an IFC model to inspect warnings and errors in 3D space."
        action={
          <Button asChild size="sm">
            <Link href="/projects">Go to Projects</Link>
          </Button>
        }
      />
    );
  }

  if (!versionId) {
    return (
      <EmptyState
        icon={Box}
        title="No processed model version selected"
        description="Upload and process an IFC model in Projects to view spatial element locations and 3D issue markers."
        action={
          <Button asChild size="sm">
            <Link href="/projects">Upload IFC Model</Link>
          </Button>
        }
      />
    );
  }

  if (isError) {
    return <ErrorState onRetry={() => refetch()} />;
  }

  const errorCount = locatedIssues.filter((i) => i.severity === "error").length;
  const warningCount = locatedIssues.filter((i) => i.severity === "warning").length;
  const infoCount = locatedIssues.filter((i) => i.severity === "info").length;

  const sceneLayout: Partial<Layout> = {
    margin: { l: 0, r: 0, t: 0, b: 0 },
    showlegend: true,
    legend: {
      orientation: "h",
      y: 1.02,
      x: 0,
      font: { color: theme?.mutedColor, size: 11 },
    },
    scene: {
      bgcolor: "transparent",
      aspectmode: "data",
      xaxis: {
        title: { text: "X (m)", font: { color: theme?.mutedColor, size: 10 } },
        gridcolor: theme?.gridColor,
        zerolinecolor: theme?.gridColor,
        tickfont: { color: theme?.mutedColor, size: 9 },
      },
      yaxis: {
        title: { text: "Y (m)", font: { color: theme?.mutedColor, size: 10 } },
        gridcolor: theme?.gridColor,
        zerolinecolor: theme?.gridColor,
        tickfont: { color: theme?.mutedColor, size: 9 },
      },
      zaxis: {
        title: { text: "Z (m)", font: { color: theme?.mutedColor, size: 10 } },
        gridcolor: theme?.gridColor,
        zerolinecolor: theme?.gridColor,
        tickfont: { color: theme?.mutedColor, size: 9 },
      },
      camera: cameraFocus
        ? {
            center: cameraFocus.center,
            eye: cameraFocus.eye,
            up: { x: 0, y: 0, z: 1 },
          }
        : {
            eye: { x: 1.45, y: -1.55, z: 0.95 },
            center: { x: 0, y: 0, z: 0 },
            up: { x: 0, y: 0, z: 1 },
          },
    },
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        {/* 3D Viewport */}
        <Card className="min-w-0 xl:col-span-2">
          <CardHeader>
            <div>
              <CardTitle>3D Spatial Issue Viewport</CardTitle>
              <CardDescription>
                Real world-space IFC coordinates (meters). Click any marker or issue to focus camera and highlight bounds.
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Select
                aria-label="Filter 3D view by building level"
                value={levelFilter}
                onChange={(e) => setLevelFilter(e.target.value)}
              >
                <option value="">All levels</option>
                {levels.map((lvl) => (
                  <option key={lvl} value={lvl}>
                    {lvl}
                  </option>
                ))}
              </Select>
              <Button variant="outline" size="sm" onClick={resetCamera}>
                <RotateCcw className="size-3.5" aria-hidden="true" />
                Reset View
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {isLoading ? (
              <p className="py-24 text-center text-xs text-muted-foreground">Loading 3D spatial model…</p>
            ) : spatialElements.length === 0 && locatedIssues.length === 0 ? (
              <EmptyState
                icon={Box}
                title="No 3D spatial coordinates available"
                description="Elements in this model version do not contain IFC ObjectPlacement coordinates. Re-process an IFC with valid spatial placements to visualize issues in 3D."
              />
            ) : (
              <ThemedPlot
                theme={theme}
                height={500}
                data={plotData}
                layout={sceneLayout}
                onClick={handlePlotClick}
                revision={cameraRevision}
              />
            )}

            {selectedIssue && (
              <div className="rounded-lg border border-primary/35 bg-elevated p-3.5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge status={selectedIssue.severity} />
                      <Badge variant="outline" className="technical-id">
                        {selectedIssue.rule_id}
                      </Badge>
                      {selectedIssue.element_category && (
                        <Badge variant="secondary">{selectedIssue.element_category}</Badge>
                      )}
                    </div>
                    <p className="text-xs font-semibold text-foreground">{selectedIssue.message}</p>
                    <p className="text-xs text-muted-foreground">
                      {selectedIssue.element_name || "Unnamed element"} ·{" "}
                      {selectedIssue.level_name || "Unassigned level"}
                    </p>
                  </div>

                  {selectedIssue.element_global_id && (
                    <Button asChild size="sm" variant="outline">
                      <Link href={`/models?element=${encodeURIComponent(selectedIssue.element_global_id)}`}>
                        Inspect Properties
                        <ArrowUpRight className="size-3.5" aria-hidden="true" />
                      </Link>
                    </Button>
                  )}
                </div>

                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2 text-[11px] text-muted-foreground">
                  {selectedIssue.element_global_id ? (
                    <CopyId value={selectedIssue.element_global_id} />
                  ) : (
                    <span>Model-wide finding</span>
                  )}
                  {selectedIssue.spatial ? (
                    <span className="technical-id">
                      XYZ: ({selectedIssue.spatial.x.toFixed(2)}, {selectedIssue.spatial.y.toFixed(2)},{" "}
                      {selectedIssue.spatial.z.toFixed(2)}) m · {selectedIssue.spatial.source}
                    </span>
                  ) : (
                    <span className="text-warning">No valid geometric coordinates</span>
                  )}
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Issues Side Panel */}
        <Card className="flex min-w-0 flex-col">
          <CardHeader>
            <div>
              <CardTitle>Findings Navigator</CardTitle>
              <CardDescription>
                {locatedIssues.length} located · {unlocatedIssues.length} unlocated
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="flex flex-1 flex-col space-y-3">
            <Tabs value={severityFilter} onValueChange={setSeverityFilter}>
              <TabsList className="grid w-full grid-cols-4">
                <TabsTrigger value="all">All</TabsTrigger>
                <TabsTrigger value="error">Err ({errorCount})</TabsTrigger>
                <TabsTrigger value="warning">Warn ({warningCount})</TabsTrigger>
                <TabsTrigger value="info">Info ({infoCount})</TabsTrigger>
              </TabsList>
            </Tabs>

            <Tabs value={listTab} onValueChange={setListTab}>
              <TabsList className="grid w-full grid-cols-2">
                <TabsTrigger value="located">Located ({filteredLocated.length})</TabsTrigger>
                <TabsTrigger value="unlocated">No Location ({filteredUnlocated.length})</TabsTrigger>
              </TabsList>
            </Tabs>

            {listTab === "located" ? (
              filteredLocated.length === 0 ? (
                <EmptyState
                  icon={Crosshair}
                  title="No located 3D findings"
                  description="No warnings or errors match the current severity and level filters."
                />
              ) : (
                <div className="max-h-[440px] space-y-2 overflow-y-auto pe-1">
                  {filteredLocated.map((issue) => {
                    const active = issue.finding_id === selectedIssueId;
                    const SevIcon =
                      issue.severity === "error"
                        ? AlertCircle
                        : issue.severity === "warning"
                          ? AlertTriangle
                          : Info;
                    return (
                      <button
                        key={issue.finding_id}
                        type="button"
                        onClick={() => focusOnIssue(issue)}
                        className={cn(
                          "w-full rounded-lg border p-2.5 text-start transition-colors",
                          active
                            ? "border-primary bg-primary/10"
                            : "border-border bg-elevated/60 hover:border-primary/40",
                        )}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-foreground">
                            <SevIcon
                              className={cn(
                                "size-3.5 shrink-0",
                                issue.severity === "error"
                                  ? "text-status-error"
                                  : issue.severity === "warning"
                                    ? "text-warning"
                                    : "text-info",
                              )}
                              aria-hidden="true"
                            />
                            <span className="technical-id">{issue.rule_id}</span>
                          </span>
                          <span className="text-[10px] text-muted-foreground">
                            {issue.level_name || "—"}
                          </span>
                        </div>
                        <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">{issue.message}</p>
                        <p className="mt-1 truncate text-[11px] font-medium text-foreground">
                          {issue.element_name || issue.element_global_id}
                        </p>
                      </button>
                    );
                  })}
                </div>
              )
            ) : filteredUnlocated.length === 0 ? (
              <EmptyState
                icon={MapPinOff}
                title="All findings have 3D coordinates"
                description="Every finding matching your filters is linked to a placed element."
              />
            ) : (
              <div className="max-h-[440px] space-y-2 overflow-y-auto pe-1">
                {filteredUnlocated.map((issue) => (
                  <button
                    key={issue.finding_id}
                    type="button"
                    onClick={() => setSelectedIssueId(issue.finding_id)}
                    className={cn(
                      "w-full rounded-lg border p-2.5 text-start transition-colors",
                      issue.finding_id === selectedIssueId
                        ? "border-primary bg-primary/10"
                        : "border-border bg-elevated/60 hover:border-primary/40",
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="technical-id text-[11px] font-semibold text-foreground">
                        {issue.rule_id}
                      </span>
                      <StatusBadge status={issue.severity} />
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">{issue.message}</p>
                    <p className="mt-1 text-[11px] text-warning">No geometric placement available</p>
                  </button>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
