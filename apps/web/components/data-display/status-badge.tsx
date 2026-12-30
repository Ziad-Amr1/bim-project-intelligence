import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Clock3,
  Info,
  Loader2,
  XCircle,
  type LucideIcon,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils/cn";

type Tone = "success" | "warning" | "info" | "destructive" | "secondary" | "default";

interface StatusSpec {
  label: string;
  tone: Tone;
  icon: LucideIcon;
  spin?: boolean;
}

const STATUS_MAP: Record<string, StatusSpec> = {
  processed: { label: "Processed", tone: "success", icon: CheckCircle2 },
  completed: { label: "Completed", tone: "success", icon: CheckCircle2 },
  open: { label: "Open", tone: "info", icon: Info },
  processing: { label: "Processing", tone: "info", icon: Loader2, spin: true },
  queued: { label: "Queued", tone: "secondary", icon: Clock3 },
  failed: { label: "Failed", tone: "destructive", icon: XCircle },
  error: { label: "Error", tone: "destructive", icon: AlertCircle },
  warning: { label: "Warning", tone: "warning", icon: AlertTriangle },
  info: { label: "Info", tone: "info", icon: Info },
  added: { label: "Added", tone: "success", icon: CheckCircle2 },
  removed: { label: "Removed", tone: "destructive", icon: XCircle },
  changed: { label: "Changed", tone: "warning", icon: AlertTriangle },
};

const BADGE_VARIANT: Record<Tone, "success" | "warning" | "info" | "destructive" | "secondary" | "default"> = {
  success: "success",
  warning: "warning",
  info: "info",
  destructive: "destructive",
  secondary: "secondary",
  default: "default",
};

export function StatusBadge({ status, label, className }: { status: string; label?: string; className?: string }) {
  const spec = STATUS_MAP[status.toLowerCase()] || {
    label: label || status,
    tone: "secondary" as Tone,
    icon: Info,
  };
  const Icon = spec.icon;
  return (
    <Badge variant={BADGE_VARIANT[spec.tone]} className={cn("shrink-0", className)}>
      <Icon className={cn("size-3", spec.spin && "animate-spin")} aria-hidden="true" />
      <span>{label || spec.label}</span>
    </Badge>
  );
}
