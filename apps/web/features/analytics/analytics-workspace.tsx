"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ThemedPlot, usePlotTheme } from "@/components/charts/themed-plot";
import { ErrorState } from "@/components/feedback/error-state";
import { useProjectOverview } from "@/lib/api/hooks";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import { categoryColor } from "@/lib/utils/chart-colors";

export function AnalyticsWorkspace() {
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);
  const { data, isLoading, isError, refetch } = useProjectOverview(selectedProjectId, selectedVersionId);
  const theme = usePlotTheme();

  if (isLoading) return <p className="text-xs text-muted-foreground">Loading analytics…</p>;
  if (isError || !data) return <ErrorState onRetry={() => refetch()} />;

  const categories = data.elements_by_category;
  const materials = data.materials.slice(0, 10).reverse();

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Category Composition Share</CardTitle>
            <CardDescription>Fixed category-to-color mapping</CardDescription>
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
                  hovertemplate: "%{label}: %{value} (%{percent})<extra></extra>",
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

        <Card>
          <CardHeader>
            <CardTitle>Area by Category</CardTitle>
            <CardDescription>Extracted area quantities (m²) grouped by element category</CardDescription>
          </CardHeader>
          <CardContent>
            <ThemedPlot
              theme={theme}
              height={320}
              data={[
                {
                  type: "bar",
                  x: categories.map((c) => c.category),
                  y: categories.map((c) => c.area_m2 || 0),
                  marker: { color: categories.map((c) => categoryColor(c.category, theme?.chartColors || [])) },
                  hovertemplate: "<b>%{x}</b><br>%{y:,.1f} m²<extra></extra>",
                },
              ]}
              layout={{
                xaxis: { tickangle: -25, tickfont: { color: theme?.mutedColor } },
                yaxis: { gridcolor: theme?.gridColor, tickfont: { color: theme?.mutedColor } },
              }}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Materials Distribution</CardTitle>
            <CardDescription>Top 10 material assignments by element count</CardDescription>
          </CardHeader>
          <CardContent>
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
                  hovertemplate: "<b>%{y}</b>: %{x}<extra></extra>",
                },
              ]}
              layout={{
                margin: { l: 140, r: 16, t: 12, b: 32 },
                xaxis: { gridcolor: theme?.gridColor, tickfont: { color: theme?.mutedColor } },
                yaxis: { tickfont: { color: theme?.fontColor, size: 10 } },
              }}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Quality Findings by Rule</CardTitle>
            <CardDescription>Frequency of triggered validation rules</CardDescription>
          </CardHeader>
          <CardContent>
            <ThemedPlot
              theme={theme}
              height={300}
              data={[
                {
                  type: "bar",
                  x: data.findings_by_rule.map((r) => r.rule_id),
                  y: data.findings_by_rule.map((r) => r.count),
                  marker: { color: theme?.chartColors[3] },
                  hovertemplate: "<b>%{x}</b><br>%{y} findings<extra></extra>",
                },
              ]}
              layout={{
                margin: { l: 44, r: 12, t: 12, b: 96 },
                xaxis: { tickangle: -25, tickfont: { color: theme?.mutedColor, size: 10 } },
                yaxis: { gridcolor: theme?.gridColor, tickfont: { color: theme?.mutedColor } },
              }}
            />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
