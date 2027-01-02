"use client";

import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from "lucide-react";

import { useToastStore, type ToastVariant } from "@/lib/store/toast-store";
import { cn } from "@/lib/utils/cn";

const VARIANT_STYLES: Record<
  ToastVariant,
  { border: string; iconColor: string; Icon: typeof CheckCircle2 }
> = {
  success: {
    border: "border-success/35 bg-surface",
    iconColor: "text-success",
    Icon: CheckCircle2,
  },
  warning: {
    border: "border-warning/40 bg-surface",
    iconColor: "text-warning",
    Icon: AlertTriangle,
  },
  error: {
    border: "border-status-error/45 bg-surface",
    iconColor: "text-status-error",
    Icon: AlertCircle,
  },
  info: {
    border: "border-info/35 bg-surface",
    iconColor: "text-info",
    Icon: Info,
  },
};

export function Toaster() {
  const toasts = useToastStore((s) => s.toasts);
  const dismiss = useToastStore((s) => s.dismiss);

  if (toasts.length === 0) return null;

  return (
    <div
      aria-label="Notifications"
      className="pointer-events-none fixed bottom-4 end-4 z-[60] flex w-full max-w-sm flex-col gap-2.5 px-4 sm:px-0"
    >
      {toasts.map((item) => {
        const cfg = VARIANT_STYLES[item.variant];
        const Icon = cfg.Icon;
        return (
          <div
            key={item.id}
            role={item.variant === "error" || item.variant === "warning" ? "alert" : "status"}
            className={cn(
              "pointer-events-auto flex items-start gap-3 rounded-lg border p-3.5 shadow-modal backdrop-blur",
              cfg.border,
            )}
          >
            <Icon className={cn("mt-0.5 size-4 shrink-0", cfg.iconColor)} aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold text-foreground">{item.title}</p>
              {item.description && (
                <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">
                  {item.description}
                </p>
              )}
            </div>
            <button
              type="button"
              onClick={() => dismiss(item.id)}
              aria-label="Dismiss notification"
              className="inline-flex size-6 shrink-0 items-center justify-center rounded text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <X className="size-3.5" aria-hidden="true" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
