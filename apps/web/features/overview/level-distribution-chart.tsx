"use client";

import { ThemedPlot, usePlotTheme } from "@/components/charts/themed-plot";
import type { LevelStat } from "@/lib/api/types";

export function LevelDistributionChart({ items }: { items: LevelStat[] }) {
  const theme = usePlotTheme();

  if (items.length === 0) {
    return (
      <p className="py-12 text-center text-xs text-muted-foreground">
        No spatial storey assignments extracted from this model.
      </p>
    );
  }

  return (
    <ThemedPlot
      theme={theme}
      height={260}
      data={[
        {
          type: "bar",
          x: items.map((l) => l.level),
          y: items.map((l) => l.count),
          marker: { color: theme?.chartColors[0] },
          hovertemplate: "<b>%{x}</b><br>%{y:,} elements<extra></extra>",
        },
      ]}
      layout={{
        margin: { l: 44, r: 12, t: 12, b: 56 },
        xaxis: {
          tickangle: -20,
          tickfont: { color: theme?.mutedColor, size: 10 },
          gridcolor: "transparent",
          automargin: true,
        },
        yaxis: {
          gridcolor: theme?.gridColor,
          zerolinecolor: theme?.gridColor,
          tickfont: { color: theme?.mutedColor },
          rangemode: "tozero",
          automargin: true,
        },
      }}
    />
  );
}
