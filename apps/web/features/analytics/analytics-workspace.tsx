"use client";

import Link from "next/link";
import { Building2, ChartColumnBig } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ThemedPlot, usePlotTheme } from "@/components/charts/themed-plot";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { useProjectOverview, useProjects } from "@/lib/api/hooks";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import { categoryColor } from "@/lib/utils/chart-colors";

export function AnalyticsWorkspace() {
  const { data: projects, isLoading: projectsLoading } = useProjects();
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);
  const { data, isLoading, isError, refetch } = useProjectOverview(selectedProjectId, selectedVersionId);
  const theme = usePlotTheme();

  if (!projectsLoading && (!projects || projects.length === 0)) {
    return (
      <EmptyState
        icon={Building2}
        title="No projects available"
        description="Create a project and upload an IFC model to view category, area, level, and material analytics."
        action={
          <Button asChild size="sm">
            <Link href="/projects">Go to Projects</Link>
          </Button>
        }
      />
    );
  }

  if (isLoading || projectsLoading) {
    return <p className="text-xs text-muted-foreground">Loading analytics…</p>;
  }
  if (isError || !data) return <ErrorState onRetry={() => refetch()} />;

  if (!data.selected_version || data.elements_by_category.length === 0) {
    return (
      <EmptyState
        icon={ChartColumnBig}
        title="No processed model data to analyze"
        description="Upload and process an IFC model in Projects to view category, area, level, and material analytics."
        action={
          <Button asChild size="sm">
            <Link href="/projects">Upload IFC Model</Link>
          </Button>
        }
      />
    );
  }

  const categories = data.elements_by_category;
  const areaCategories = categories.filter((c) => (c.area_m2 ?? 0) > 0);
  const levels = data.elements_by_level;
  const materials = data.materials.slice(0, 10).reverse();

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Card className="min-w-0">
          <CardHeader>
            <div>
              <CardTitle>Category Composition Share</CardTitle>
              <CardDescription>Proportional element count by IFC category</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <ThemedPlot
              theme={theme}
              height={320}
              data={[
                {
                  type: "pie",
                  labels: categories.map((c) => c.category),
                  values: categories.map((c) => c.count),
                  hole: 0.52,
                  marker: {
                    colors: categories.map((c) => categoryColor(c.category, theme?.chartColors || [])),
                  },
                  textinfo: "percent",
                  hovertemplate: "%{label}: %{value:,} (%{percent})<extra></extra>",
                },
              ]}
              layout={{
                showlegend: true,
                legend: { font: { color: theme?.mutedColor, size: 11 } },
                margin: { l: 12, r: 12, t: 12, b: 12 },
              }}
            />
          </CardContent>
        </Card>

        <Card className="min-w-0">
          <CardHeader>
            <div>
              <CardTitle>Area by Category</CardTitle>
              <CardDescription>Extracted surface area (m²) grouped by element category</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            {areaCategories.length === 0 ? (
              <EmptyState
                icon={ChartColumnBig}
                title="No area quantities extracted"
                description="Export your IFC model with Base Quantities (Qto_*) enabled to populate area charts."
              />
            ) : (
              <ThemedPlot
                theme={theme}
                height={320}
                data={[
                  {
                    type: "bar",
                    x: areaCategories.map((c) => c.category),
                    y: areaCategories.map((c) => c.area_m2 || 0),
                    marker: {
                      color: areaCategories.map((c) =>
                        categoryColor(c.category, theme?.chartColors || []),
                      ),
                    },
                    hovertemplate: "<b>%{x}</b><br>%{y:,.1f} m²<extra></extra>",
                  },
                ]}
                layout={{
                  xaxis: { tickangle: -20, tickfont: { color: theme?.mutedColor }, automargin: true },
                  yaxis: {
                    gridcolor: theme?.gridColor,
                    tickfont: { color: theme?.mutedColor },
                    rangemode: "tozero",
                    automargin: true,
                  },
                }}
              />
            )}
          </CardContent>
        </Card>

        <Card className="min-w-0">
          <CardHeader>
            <div>
              <CardTitle>Elements by Building Level</CardTitle>
              <CardDescription>Spatial distribution across building storeys</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            {levels.length === 0 ? (
              <EmptyState
                icon={ChartColumnBig}
                title="No storey assignments"
                description="Elements in this model version are not assigned to building storeys."
              />
            ) : (
              <ThemedPlot
                theme={theme}
                height={300}
                data={[
                  {
                    type: "bar",
                    x: levels.map((l) => l.level),
                    y: levels.map((l) => l.count),
                    marker: { color: theme?.chartColors[0] },
                    hovertemplate: "<b>%{x}</b>: %{y:,} elements<extra></extra>",
                  },
                ]}
                layout={{
                  margin: { l: 44, r: 12, t: 12, b: 64 },
                  xaxis: {
                    tickangle: -20,
                    tickfont: { color: theme?.mutedColor, size: 10 },
                    automargin: true,
                  },
                  yaxis: {
                    gridcolor: theme?.gridColor,
                    tickfont: { color: theme?.mutedColor },
                    rangemode: "tozero",
                    automargin: true,
                  },
                }}
              />
            )}
          </CardContent>
        </Card>

        <Card className="min-w-0">
          <CardHeader>
            <div>
              <CardTitle>Materials Distribution</CardTitle>
              <CardDescription>Top material assignments by element count</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            {materials.length === 0 ? (
              <EmptyState
                icon={ChartColumnBig}
                title="No material data extracted"
                description="No IFC material associations were found in this model version."
              />
            ) : (
              <ThemedPlot
                theme={theme}
                height={300}
                data={[
                  {
                    type: "bar",
                    orientation: "h",
                    x: materials.map((m) => m.element_count),
                    y: materials.map((m) => m.material),
                    marker: { color: theme?.chartColors[1] },
                    hovertemplate: "<b>%{y}</b>: %{x:,} elements<extra></extra>",
                  },
                ]}
                layout={{
                  margin: { l: 132, r: 16, t: 12, b: 36 },
                  xaxis: {
                    gridcolor: theme?.gridColor,
                    tickfont: { color: theme?.mutedColor },
                    rangemode: "tozero",
                    automargin: true,
                  },
                  yaxis: { tickfont: { color: theme?.fontColor, size: 10 }, automargin: true },
                }}
              />
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
