"use client";

import { AlertTriangle, RotateCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

export function ErrorState({
  title = "Unable to load project data",
  description,
  onRetry,
}: {
  title?: string;
  description?: string;
  onRetry?: () => void;
}) {
  return (
    <Card className="relative overflow-hidden border-status-error/30 bg-status-error/5">
      <span className="absolute inset-y-0 start-0 w-1 bg-brand" aria-hidden="true" />
      <CardContent className="flex flex-wrap items-center justify-between gap-4 p-4 ps-5">
        <div className="flex items-start gap-3">
          <AlertTriangle className="mt-0.5 size-5 shrink-0 text-status-error" aria-hidden="true" />
          <div>
            <h3 className="text-sm font-semibold text-foreground">{title}</h3>
            <p className="mt-1 text-xs text-muted-foreground">
              {description ||
                "The API may still be starting. Confirm FastAPI is running on http://localhost:8000 and retry."}
            </p>
          </div>
        </div>
        {onRetry ? (
          <Button variant="outline" size="sm" onClick={onRetry}>
            <RotateCw className="size-3.5" aria-hidden="true" />
            Retry
          </Button>
        ) : null}
      </CardContent>
    </Card>
  );
}
