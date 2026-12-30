"use client";

import { ThemedPlot, usePlotTheme } from "@/components/charts/themed-plot";
import { categoryColor } from "@/lib/utils/chart-colors";
import type { CategoryStat } from "@/lib/api/types";

export function CategoryBreakdownChart({ items }: { items: CategoryStat[] }) {
  const theme = usePlotTheme();
  const sorted = [...items].sort((a, b) => a.count - b.count).slice(-12);

  return (
    <ThemedPlot
      theme={theme}
      height={300}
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
          hovertemplate: "<b>%{y}</b><br>%{x:,} elements<extra></extra>",
          cliponaxis: false,
        },
      ]}
      layout={{
        margin: { l: 104, r: 52, t: 12, b: 32 },
        xaxis: {
          gridcolor: theme?.gridColor,
          zerolinecolor: theme?.gridColor,
          tickfont: { color: theme?.mutedColor },
        },
        yaxis: {
          tickfont: { color: theme?.fontColor, size: 11 },
          automargin: true,
        },
      }}
    />
  );
}
