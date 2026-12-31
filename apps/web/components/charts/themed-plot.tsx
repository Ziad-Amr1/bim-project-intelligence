"use client";

import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import type { PlotParams } from "react-plotly.js";

const PlotComponent = dynamic<PlotParams>(() => import("./plot"), {
  ssr: false,
  loading: () => (
    <div className="flex h-64 items-center justify-center text-xs text-muted-foreground">
      Loading chart...
    </div>
  ),
});

export interface PlotTheme {
  fontColor: string;
  mutedColor: string;
  gridColor: string;
  surfaceColor: string;
  chartColors: string[];
}

function hslVar(name: string): string {
  const raw = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return raw ? `hsl(${raw.split(/\s+/).join(", ")})` : "#8B5CF6";
}

export function usePlotTheme(): PlotTheme | null {
  const [theme, setTheme] = useState<PlotTheme | null>(null);

  useEffect(() => {
    const read = () => {
      setTheme({
        fontColor: hslVar("--foreground"),
        mutedColor: hslVar("--muted-foreground"),
        gridColor: hslVar("--border"),
        surfaceColor: hslVar("--surface"),
        chartColors: [1, 2, 3, 4, 5, 6].map((n) => hslVar(`--chart-${n}`)),
      });
    };
    read();
    const observer = new MutationObserver(read);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => observer.disconnect();
  }, []);

  return theme;
}

export function ThemedPlot({
  data,
  layout,
  height = 280,
  theme,
}: {
  data: PlotParams["data"];
  layout?: PlotParams["layout"];
  height?: number;
  theme: PlotTheme | null;
}) {
  if (!theme) {
    return <div style={{ height }} className="animate-pulse rounded bg-muted/50" />;
  }

  return (
    <PlotComponent
      data={data}
      layout={{
        paper_bgcolor: "transparent",
        plot_bgcolor: "transparent",
        font: { family: "Inter, sans-serif", size: 11, color: theme.mutedColor },
        margin: { l: 44, r: 16, t: 16, b: 40 },
        showlegend: false,
        ...layout,
      }}
      config={{ displayModeBar: false, responsive: true, staticPlot: false }}
      useResizeHandler
      style={{ width: "100%", height }}
    />
  );
}
