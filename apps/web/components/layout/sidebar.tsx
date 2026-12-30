"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Box, PanelLeftClose, PanelLeftOpen } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils/cn";
import { WORKSPACE_NAV } from "./nav-config";

export function Sidebar() {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);

  return (
    <aside
      className={cn(
        "sticky top-0 flex h-screen shrink-0 flex-col border-e border-border bg-surface transition-all duration-normal",
        collapsed ? "w-[var(--sidebar-collapsed-width)]" : "w-[var(--sidebar-width)]",
      )}
      aria-label="Workspace navigation"
    >
      <div className="flex h-[var(--header-height)] items-center justify-between border-b border-border px-3.5">
        <Link href="/" className="flex min-w-0 items-center gap-2.5 rounded">
          <span className="flex size-8 shrink-0 items-center justify-center rounded-md border border-primary/30 bg-primary-muted text-primary">
            <Box className="size-4" aria-hidden="true" />
          </span>
          {!collapsed && (
            <span className="flex min-w-0 flex-col leading-tight">
              <span className="flex items-center gap-1.5 text-base font-bold tracking-wider text-foreground">
                REKA
                <span className="rounded border border-border bg-muted px-1 py-px text-[9px] font-medium tracking-normal text-muted-foreground">
                  BETA
                </span>
              </span>
              <span className="truncate text-[10px] text-muted-foreground">
                BIM Project Intelligence
              </span>
            </span>
          )}
        </Link>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setCollapsed((prev) => !prev)}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="size-7 shrink-0"
        >
          {collapsed ? (
            <PanelLeftOpen className="size-4 rtl:-scale-x-100" aria-hidden="true" />
          ) : (
            <PanelLeftClose className="size-4 rtl:-scale-x-100" aria-hidden="true" />
          )}
        </Button>
      </div>

      <nav className="flex-1 space-y-0.5 overflow-y-auto p-2.5" aria-label="Main workspaces">
        {!collapsed && (
          <p className="px-2 pb-2 pt-1 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
            Workspaces
          </p>
        )}
        {WORKSPACE_NAV.map((item) => {
          const active =
            item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              title={item.label}
              aria-current={active ? "page" : undefined}
              className={cn(
                "group relative flex items-center gap-2.5 rounded px-2.5 py-2 text-[13px] font-medium transition-colors duration-fast",
                active
                  ? "bg-primary/10 text-primary"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground",
                collapsed && "justify-center px-0",
              )}
            >
              {active && (
                <span
                  className="absolute inset-y-1.5 start-0 w-0.5 rounded bg-primary"
                  aria-hidden="true"
                />
              )}
              <Icon className="size-4 shrink-0" aria-hidden="true" />
              {!collapsed && <span className="truncate">{item.label}</span>}
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-border p-3 text-[11px] leading-snug text-muted-foreground">
        {!collapsed ? (
          <>
            <p className="font-medium text-foreground">Codename: REKA</p>
            <p className="mt-0.5">Commercial brand clearance pending.</p>
          </>
        ) : (
          <span className="block text-center technical-id">v0.1</span>
        )}
      </div>
    </aside>
  );
}
