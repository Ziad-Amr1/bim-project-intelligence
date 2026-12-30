import type { LucideIcon } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils/cn";

interface KpiCardProps {
  label: string;
  value: string | number;
  unit?: string;
  icon?: LucideIcon;
  hint?: string;
  accent?: "primary" | "success" | "warning" | "info" | "neutral";
  className?: string;
}

const ICON_STYLES: Record<NonNullable<KpiCardProps["accent"]>, string> = {
  primary: "bg-primary/12 text-primary border-primary/20",
  success: "bg-success/12 text-success border-success/20",
  warning: "bg-warning/12 text-warning border-warning/20",
  info: "bg-info/12 text-info border-info/20",
  neutral: "bg-muted text-muted-foreground border-border",
};

export function KpiCard({
  label,
  value,
  unit,
  icon: Icon,
  hint,
  accent = "primary",
  className,
}: KpiCardProps) {
  return (
    <Card className={cn("overflow-hidden", className)}>
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-3">
          <span className="text-xs font-medium text-muted-foreground">{label}</span>
          {Icon ? (
            <span
              className={cn(
                "flex size-7 items-center justify-center rounded border",
                ICON_STYLES[accent],
              )}
            >
              <Icon className="size-3.5" aria-hidden="true" />
            </span>
          ) : null}
        </div>
        <div className="mt-2 flex items-baseline gap-1.5">
          <span className="metric-value text-[28px] font-semibold leading-8 tracking-tight text-foreground">
            {value}
          </span>
          {unit ? <span className="text-xs font-medium text-muted-foreground">{unit}</span> : null}
        </div>
        {hint ? <p className="mt-2 truncate text-xs text-muted-foreground">{hint}</p> : null}
      </CardContent>
    </Card>
  );
}
