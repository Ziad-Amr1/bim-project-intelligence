"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { AlertCircle, Check, Copy, RefreshCw, ShieldAlert } from "lucide-react";

import { Button } from "@/components/ui/button";
import { lookupErrorDefinition } from "@/lib/diagnostics/catalog";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const [copied, setCopied] = useState(false);
  const [showTech, setShowTech] = useState(false);
  const def = lookupErrorDefinition("REKA-UI-001");
  const diagnosticId = useMemo(
    () =>
      error.digest ||
      (typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `ui-${Date.now()}`),
    [error.digest],
  );

  async function copyDetails() {
    const text = [
      `Error Code: ${def?.code || "REKA-UI-001"}`,
      `Diagnostic ID: ${diagnosticId}`,
      `Title: ${def?.title || "Workspace display error"}`,
      `Message: ${def?.user_message || "Something went wrong while displaying this workspace."}`,
    ].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard may be unavailable
    }
  }

  return (
    <div className="flex min-h-[70vh] items-center justify-center p-6">
      <div className="w-full max-w-lg rounded-xl border border-status-error/35 bg-surface p-6 shadow-modal">
        <div className="flex items-start gap-3">
          <span className="flex size-10 shrink-0 items-center justify-center rounded-lg border border-status-error/30 bg-status-error/10 text-status-error">
            <AlertCircle className="size-5" aria-hidden="true" />
          </span>
          <div className="min-w-0 flex-1">
            <h1 className="text-base font-semibold text-foreground">
              REKA couldn&apos;t complete this operation
            </h1>
            <p className="mt-1 text-sm font-medium text-foreground">
              {def?.user_message || "Something went wrong while displaying this workspace."}
            </p>
            <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
              {def?.recovery_action || "Click Try Again to reload the workspace, or export a Diagnostic Report."}
            </p>
          </div>
        </div>

        <div className="mt-4 rounded-lg border border-border bg-elevated px-3.5 py-2.5 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="text-muted-foreground">Error Code</span>
            <span className="technical-id font-semibold text-foreground">{def?.code || "REKA-UI-001"}</span>
          </div>
          <div className="mt-1 flex items-center justify-between gap-2">
            <span className="text-muted-foreground">Diagnostic ID</span>
            <span className="technical-id text-foreground">{diagnosticId}</span>
          </div>
        </div>

        <div className="mt-3">
          <button
            type="button"
            onClick={() => setShowTech((v) => !v)}
            className="text-xs font-medium text-primary hover:underline"
          >
            {showTech ? "Hide technical details" : "Show technical details"}
          </button>
          {showTech && (
            <pre className="mt-2 max-h-32 overflow-auto rounded border border-border bg-background p-2.5 text-[11px] text-muted-foreground">
              {error.message || "Unexpected rendering exception"}
            </pre>
          )}
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-2">
          <Button size="sm" onClick={() => reset()}>
            <RefreshCw className="size-3.5" aria-hidden="true" />
            Try Again
          </Button>
          <Button size="sm" variant="outline" onClick={copyDetails}>
            {copied ? <Check className="size-3.5 text-success" /> : <Copy className="size-3.5" />}
            {copied ? "Copied" : "Copy Error Details"}
          </Button>
          <Button asChild size="sm" variant="outline">
            <Link href="/diagnostics">
              <ShieldAlert className="size-3.5" aria-hidden="true" />
              Diagnostics Center
            </Link>
          </Button>
        </div>
      </div>
    </div>
  );
}
