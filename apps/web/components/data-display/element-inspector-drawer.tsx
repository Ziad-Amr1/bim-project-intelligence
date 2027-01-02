"use client";

import { useMemo } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { Layers, X } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CopyId } from "@/components/data-display/copy-id-button";
import type { ElementItem } from "@/lib/api/types";

interface ElementInspectorDrawerProps {
  element: ElementItem | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function ElementInspectorDrawer({
  element,
  open,
  onOpenChange,
}: ElementInspectorDrawerProps) {
  const groupedProperties = useMemo(() => {
    if (!element) return [];
    const map = new Map<string, ElementItem["properties"]>();
    for (const prop of element.properties) {
      const list = map.get(prop.pset_name) || [];
      list.push(prop);
      map.set(prop.pset_name, list);
    }
    return Array.from(map.entries());
  }, [element]);

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/50 backdrop-blur-[1px] transition-opacity" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed inset-y-0 end-0 z-50 flex w-full max-w-lg flex-col border-s border-border bg-surface shadow-modal focus:outline-none"
        >
          <div className="flex items-start justify-between gap-3 border-b border-border px-5 py-4">
            <div className="min-w-0 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Layers className="size-4 text-primary" aria-hidden="true" />
                {element && <Badge variant="outline">{element.category}</Badge>}
                {element && (
                  <Badge variant="secondary" className="technical-id">
                    {element.ifc_entity_type}
                  </Badge>
                )}
              </div>
              <Dialog.Title className="truncate text-base font-semibold text-foreground">
                {element?.name || element?.ifc_entity_type || "Element Inspector"}
              </Dialog.Title>
              {element && <CopyId value={element.global_id} />}
            </div>
            <Dialog.Close asChild>
              <Button variant="ghost" size="icon" aria-label="Close element inspector">
                <X className="size-4" aria-hidden="true" />
              </Button>
            </Dialog.Close>
          </div>

          <div className="flex-1 space-y-5 overflow-y-auto px-5 py-4">
            {element && (
              <>
                <div className="grid grid-cols-2 gap-3 rounded-lg border border-border bg-elevated p-3.5 text-xs">
                  <div>
                    <span className="block text-[11px] text-muted-foreground">Type</span>
                    <span className="mt-0.5 block font-medium text-foreground">
                      {element.type_name || "Unassigned"}
                    </span>
                  </div>
                  <div>
                    <span className="block text-[11px] text-muted-foreground">Level / Storey</span>
                    <span className="mt-0.5 block font-medium text-foreground">
                      {element.level_name || "Unassigned"}
                    </span>
                  </div>
                  <div>
                    <span className="block text-[11px] text-muted-foreground">External</span>
                    <span className="mt-0.5 block font-medium text-foreground">
                      {element.is_external === null || element.is_external === undefined
                        ? "Not specified"
                        : element.is_external
                          ? "Yes"
                          : "No"}
                    </span>
                  </div>
                  <div>
                    <span className="block text-[11px] text-muted-foreground">Materials</span>
                    <span className="mt-0.5 block font-medium text-foreground">
                      {element.material_names.length ? element.material_names.join(", ") : "None"}
                    </span>
                  </div>
                </div>

                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                      IFC Property Sets
                    </h3>
                    <span className="technical-id text-[11px] text-muted-foreground">
                      {element.properties.length} properties
                    </span>
                  </div>

                  {groupedProperties.length === 0 ? (
                    <p className="rounded-lg border border-dashed border-border p-4 text-center text-xs text-muted-foreground">
                      No property sets attached to this element.
                    </p>
                  ) : (
                    <div className="space-y-3">
                      {groupedProperties.map(([psetName, props]) => (
                        <div key={psetName} className="rounded-lg border border-border bg-elevated p-3.5">
                          <h4 className="technical-id mb-2.5 text-xs font-semibold text-primary">
                            {psetName}
                          </h4>
                          <dl className="divide-y divide-border/60 text-xs">
                            {props.map((p, i) => (
                              <div
                                key={`${p.name}-${i}`}
                                className="flex items-baseline justify-between gap-3 py-1.5 first:pt-0 last:pb-0"
                              >
                                <dt className="text-muted-foreground">{p.name}</dt>
                                <dd className="metric-value text-end font-medium text-foreground">
                                  {p.value === null || p.value === undefined
                                    ? "—"
                                    : `${String(p.value)}${p.unit ? ` ${p.unit}` : ""}`}
                                </dd>
                              </div>
                            ))}
                          </dl>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
