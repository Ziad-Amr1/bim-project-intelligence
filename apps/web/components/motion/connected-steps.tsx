"use client";

import { AlertCircle, Check, Loader2 } from "lucide-react";

import { cn } from "@/lib/utils/cn";

export type StepStatus = "upcoming" | "active" | "completed" | "failed";

export interface ProgressStep {
  id: string;
  label: string;
  detail?: string;
  status: StepStatus;
  indeterminate?: boolean;
}

export function ConnectedSteps({
  steps,
  className,
}: {
  steps: ProgressStep[];
  className?: string;
}) {
  return (
    <ol
      aria-label="Workflow progress"
      className={cn("flex w-full items-start justify-between gap-2", className)}
    >
      {steps.map((step, index) => {
        const isLast = index === steps.length - 1;
        const lineFilled = step.status === "completed";
        return (
          <li key={step.id} className="flex min-w-0 flex-1 items-start gap-2">
            <div className="flex min-w-0 flex-1 flex-col gap-1">
              <div className="flex items-center gap-2">
                <span
                  aria-current={step.status === "active" ? "step" : undefined}
                  className={cn(
                    "flex size-6 shrink-0 items-center justify-center rounded-full border text-[11px] font-semibold transition-all duration-[var(--motion-standard)] ease-[var(--ease-out)]",
                    step.status === "completed" &&
                      "border-status-success bg-status-success/15 text-status-success",
                    step.status === "active" &&
                      "border-primary bg-primary/15 text-primary ring-2 ring-primary/25",
                    step.status === "failed" &&
                      "border-status-error bg-status-error/15 text-status-error",
                    step.status === "upcoming" &&
                      "border-border bg-surface text-muted-foreground",
                  )}
                >
                  {step.status === "completed" ? (
                    <Check className="size-3.5" aria-hidden="true" />
                  ) : step.status === "failed" ? (
                    <AlertCircle className="size-3.5" aria-hidden="true" />
                  ) : step.status === "active" && step.indeterminate ? (
                    <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
                  ) : (
                    index + 1
                  )}
                </span>
                {!isLast && (
                  <div className="relative h-0.5 flex-1 overflow-hidden rounded-full bg-border">
                    <div
                      className={cn(
                        "h-full origin-left rounded-full transition-transform duration-[var(--motion-extended)] ease-[var(--ease-out)]",
                        step.status === "failed" ? "bg-status-error" : "bg-primary",
                        lineFilled ? "scale-x-100" : step.status === "active" ? "scale-x-50" : "scale-x-0",
                      )}
                    />
                  </div>
                )}
              </div>
              <div className="pr-2">
                <p
                  className={cn(
                    "truncate text-xs font-medium",
                    step.status === "upcoming" ? "text-muted-foreground" : "text-foreground",
                  )}
                >
                  {step.label}
                </p>
                {step.detail && (
                  <p className="truncate text-[11px] text-muted-foreground">{step.detail}</p>
                )}
              </div>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
