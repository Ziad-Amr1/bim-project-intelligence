"use client";

import { ThemedPlot, usePlotTheme } from "@/components/charts/themed-plot";
import { categoryColor } from "@/lib/utils/chart-colors";
import type { CategoryStat } from "@/lib/api/types";

export function CategoryBreakdownChart({ items }: { items: CategoryStat[] }) {
  const theme = usePlotTheme();
  const sorted = [...items].sort((a, b) => a.count - b.count).slice(-12);
  const maxCount = sorted.reduce((m, c) => Math.max(m, c.count), 0);

  if (sorted.length === 0) {
    return (
      <p className="py-12 text-center text-xs text-muted-foreground">
        No category distribution data available for this version.
      </p>
    );
  }

  return (
    <ThemedPlot
      theme={theme}
      height={Math.max(240, Math.min(360, sorted.length * 42 + 56))}
      data={[
        {
          type: "bar",
          orientation: "h",
          x: sorted.map((c) => c.count),
          y: sorted.map((c) => c.category),
          text: sorted.map((c) => `${c.share_percent.toFixed(1)}%`),
          textposition: "outside",
          textfont: { color: theme?.mutedColor, size: 11 },
          marker: {
            color: sorted.map((c) => categoryColor(c.category, theme?.chartColors || [])),
          },
          hovertemplate: "<b>%{y}</b><br>%{x:,} elements (%{text})<extra></extra>",
          cliponaxis: false,
        },
      ]}
      layout={{
        margin: { l: 108, r: 58, t: 12, b: 36 },
        xaxis: {
          gridcolor: theme?.gridColor,
          zerolinecolor: theme?.gridColor,
          tickfont: { color: theme?.mutedColor },
          rangemode: "tozero",
          range: maxCount > 0 ? [0, maxCount * 1.18] : undefined,
          automargin: true,
        },
        yaxis: {
          tickfont: { color: theme?.fontColor, size: 11 },
          automargin: true,
        },
      }}
    />
  );
}
