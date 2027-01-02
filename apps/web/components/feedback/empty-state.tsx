import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { BrandMark } from "@/components/brand/brand-logo";
import { Card, CardContent } from "@/components/ui/card";

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon?: LucideIcon;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <Card className="reka-empty-reveal relative overflow-hidden border-dashed">
      <div className="h-0.5 w-full bg-brand/60" aria-hidden="true" />
      <CardContent className="flex flex-col items-center justify-center px-6 py-12 text-center">
        {Icon ? (
          <div className="mb-3 flex size-10 items-center justify-center rounded-lg border border-primary/25 bg-primary-muted text-primary">
            <Icon className="size-5" aria-hidden="true" />
          </div>
        ) : (
          <div className="mb-3 flex size-12 items-center justify-center rounded-xl border border-primary/25 bg-primary-muted">
            <BrandMark size={30} />
          </div>
        )}
        <h3 className="text-sm font-semibold text-foreground">{title}</h3>
        <p className="mt-1 max-w-md text-xs leading-relaxed text-muted-foreground">{description}</p>
        {action ? <div className="mt-4">{action}</div> : null}
      </CardContent>
    </Card>
  );
}
