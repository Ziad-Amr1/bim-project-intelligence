"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";

import { toast } from "@/lib/store/toast-store";
import { cn } from "@/lib/utils/cn";

export function CopyId({
  value,
  className,
}: {
  value: string;
  className?: string;
}) {
  const [copied, setCopied] = useState(false);

  async function handleCopy(e: React.MouseEvent) {
    e.stopPropagation();
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      toast.info("Copied GlobalId", { description: value, durationMs: 2200, sound: false, dedupeKey: "copy-gid" });
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard API may be unavailable in non-secure contexts
    }
  }

  return (
    <span className={cn("inline-flex items-center gap-1.5", className)}>
      <span className="technical-id text-muted-foreground">{value}</span>
      <button
        type="button"
        onClick={handleCopy}
        title={copied ? "Copied GlobalId" : "Copy GlobalId"}
        aria-label={`Copy ${value}`}
        className="inline-flex size-5 items-center justify-center rounded text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        {copied ? (
          <Check className="size-3 text-success" aria-hidden="true" />
        ) : (
          <Copy className="size-3" aria-hidden="true" />
        )}
      </button>
    </span>
  );
}
