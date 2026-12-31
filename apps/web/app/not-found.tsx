import Link from "next/link";

import { BrandMark } from "@/components/brand/brand-logo";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <div className="relative w-full max-w-md overflow-hidden rounded-xl border border-border bg-surface p-8 text-center shadow-surface">
        <div className="absolute inset-x-0 top-0 h-1 bg-brand" aria-hidden="true" />
        <div className="mx-auto flex size-16 items-center justify-center rounded-2xl border border-primary/25 bg-primary-muted">
          <BrandMark size={40} />
        </div>
        <p className="technical-id mt-4 text-xs font-semibold text-primary">404</p>
        <h1 className="mt-1 text-lg font-semibold text-foreground">Workspace page not found</h1>
        <p className="mt-2 text-xs text-muted-foreground">
          This route is not part of the REKA BIM Project Intelligence Platform workspaces.
        </p>
        <Button asChild size="sm" className="mt-6">
          <Link href="/">Return to Project Overview</Link>
        </Button>
      </div>
    </div>
  );
}
