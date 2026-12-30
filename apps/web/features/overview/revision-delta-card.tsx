"use client";

import Link from "next/link";
import { ArrowRight, GitCompareArrows, Minus, Plus, RefreshCw, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useCompareVersions } from "@/lib/api/hooks";
import type { ModelVersionSummary } from "@/lib/api/types";

export function RevisionDeltaCard({ versions }: { versions: ModelVersionSummary[] }) {
  const processed = versions
    .filter((v) => v.status === "processed")
    .sort((a, b) => new Date(b.uploaded_at).getTime() - new Date(a.uploaded_at).getTime());
  const latest = processed[0];
  const previous = processed[1];

  const { data, isLoading } = useCompareVersions(previous?.id || null, latest?.id || null);

  return (
    <Card className="flex flex-col">
      <CardHeader>
        <div>
          <CardTitle>Revision Delta</CardTitle>
          <CardDescription>
            {previous && latest
              ? `${previous.version_label} → ${latest.version_label}`
              : "Requires two processed revisions"}
          </CardDescription>
        </div>
        <GitCompareArrows className="size-4 text-primary" aria-hidden="true" />
      </CardHeader>
      <CardContent className="flex flex-1 flex-col justify-between gap-4">
        {previous && latest ? (
          isLoading ? (
            <div className="space-y-2">
              <div className="h-12 animate-pulse rounded bg-muted" />
              <div className="h-12 animate-pulse rounded bg-muted" />
            </div>
          ) : data ? (
            <div className="grid grid-cols-2 gap-2.5">
              <DeltaStat
                label="Added"
                value={data.added_count}
                icon={Plus}
                className="border-success/25 bg-success/10 text-success"
              />
              <DeltaStat
                label="Removed"
                value={data.removed_count}
                icon={Trash2}
                className="border-status-error/25 bg-status-error/10 text-status-error"
              />
              <DeltaStat
                label="Modified"
                value={data.changed_count}
                icon={RefreshCw}
                className="border-warning/30 bg-warning/10 text-warning"
              />
              <DeltaStat
                label="Unchanged"
                value={data.unchanged_count}
                icon={Minus}
                className="border-border bg-muted/60 text-muted-foreground"
              />
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">Comparison unavailable for selected versions.</p>
          )
        ) : (
          <p className="text-xs leading-relaxed text-muted-foreground">
            Upload a second IFC revision from the same source model to track added, removed, and modified
            elements automatically.
          </p>
        )}

        <Button asChild variant="outline" size="sm" className="w-full">
          <Link href="/versions">
            Open Version Comparison
            <ArrowRight className="size-3.5 rtl:-scale-x-100" aria-hidden="true" />
          </Link>
        </Button>
      </CardContent>
    </Card>
  );
}

function DeltaStat({
  label,
  value,
  icon: Icon,
  className,
}: {
  label: string;
  value: number;
  icon: typeof Plus;
  className: string;
}) {
  return (
    <div className={`rounded border p-2.5 ${className}`}>
      <div className="flex items-center justify-between text-[11px] font-medium">
        <span>{label}</span>
        <Icon className="size-3" aria-hidden="true" />
      </div>
      <div className="metric-value mt-1 text-xl font-semibold">{value}</div>
    </div>
  );
}
