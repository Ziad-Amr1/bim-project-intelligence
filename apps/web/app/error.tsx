"use client";

import Link from "next/link";
import { RotateCw } from "lucide-react";

import { BrandMark } from "@/components/brand/brand-logo";
import { Button } from "@/components/ui/button";

export default function GlobalErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <div className="relative w-full max-w-lg overflow-hidden rounded-xl border border-border bg-surface p-8 shadow-surface">
        <div className="absolute inset-x-0 top-0 h-1 bg-brand" aria-hidden="true" />
        <div className="flex items-start gap-4">
          <BrandMark size={40} />
          <div className="min-w-0">
            <p className="text-xs font-semibold uppercase tracking-wider text-primary">REKA Workspace</p>
            <h1 className="mt-1 text-lg font-semibold text-foreground">This view could not be loaded</h1>
            <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
              The view encountered an unexpected problem. Confirm the local API service is running and try again.
            </p>
            {error.digest ? (
              <p className="technical-id mt-2 text-[11px] text-muted-foreground">Reference: {error.digest}</p>
            ) : null}
          </div>
        </div>
        <div className="mt-6 flex flex-wrap items-center gap-2">
          <Button size="sm" onClick={reset}>
            <RotateCw className="size-3.5" aria-hidden="true" />
            Try again
          </Button>
          <Button asChild variant="outline" size="sm">
            <Link href="/">Back to Project Overview</Link>
          </Button>
        </div>
      </div>
    </div>
  );
}
