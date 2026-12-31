"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { PanelLeftClose, PanelLeftOpen } from "lucide-react";

import { BrandLockup, BrandMark } from "@/components/brand/brand-logo";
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
      <div className="border-b border-border bg-[#F3F1ED] dark:bg-[#110F1C]">
        <div className="h-0.5 w-full bg-brand" aria-hidden="true" />
        {collapsed ? (
          <div className="flex flex-col items-center gap-2 px-1 py-3">
            <Link href="/" aria-label="REKA home" className="rounded">
              <BrandMark size={34} className="rounded-lg" />
            </Link>
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setCollapsed(false)}
              aria-label="Expand sidebar"
              className="size-7 shrink-0 text-muted-foreground hover:text-foreground"
            >
              <PanelLeftOpen className="size-4 rtl:-scale-x-100" aria-hidden="true" />
            </Button>
          </div>
        ) : (
          <div className="flex items-center justify-between gap-1 px-2.5 py-2.5">
            <Link href="/" aria-label="REKA home" className="flex min-w-0 items-center rounded">
              <BrandLockup width={168} />
            </Link>
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setCollapsed(true)}
              aria-label="Collapse sidebar"
              className="size-7 shrink-0 text-muted-foreground hover:text-foreground"
            >
              <PanelLeftClose className="size-4 rtl:-scale-x-100" aria-hidden="true" />
            </Button>
          </div>
        )}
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
                  ? "bg-primary/10 font-semibold text-primary"
                  : "text-muted-foreground hover:bg-primary-muted/50 hover:text-foreground",
                collapsed && "justify-center px-0",
              )}
            >
              {active && (
                <span
                  className="absolute inset-y-1.5 start-0 w-0.5 rounded bg-brand"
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
            <p className="font-semibold text-foreground">REKA</p>
            <p className="mt-0.5">BIM Project Intelligence Platform</p>
            <p className="technical-id mt-1 text-[10px]">v0.2.0-alpha.1 · Alpha</p>
          </>
        ) : (
          <span className="technical-id block text-center text-[10px]">v0.2</span>
        )}
      </div>
    </aside>
  );
}
