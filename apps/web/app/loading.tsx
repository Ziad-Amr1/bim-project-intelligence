import { BrandMark } from "@/components/brand/brand-logo";

export default function Loading() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <div className="relative w-full max-w-md overflow-hidden rounded-xl border border-border bg-surface p-8 text-center shadow-surface">
        <div className="absolute inset-x-0 top-0 h-1 bg-brand" aria-hidden="true" />
        <div className="mx-auto flex size-16 items-center justify-center rounded-2xl border border-primary/25 bg-primary-muted">
          <BrandMark size={40} />
        </div>
        <p className="mt-4 text-sm font-semibold text-foreground">Loading REKA workspace</p>
        <p className="mt-1 text-xs text-muted-foreground">
          BIM Project Intelligence Platform — preparing project data
        </p>
        <div className="mx-auto mt-5 h-1 w-40 overflow-hidden rounded bg-muted" role="progressbar" aria-label="Loading workspace">
          <div className="h-full w-1/2 animate-pulse rounded bg-brand" />
        </div>
      </div>
    </div>
  );
}
