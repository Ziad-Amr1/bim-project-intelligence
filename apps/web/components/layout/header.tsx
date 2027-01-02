"use client";

import { usePathname } from "next/navigation";
import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { FolderKanban, GitBranch, Menu, Volume2, VolumeX } from "lucide-react";

import { BrandMark } from "@/components/brand/brand-logo";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { apiFetch } from "@/lib/api/client";
import { useProjectDetail, useProjects } from "@/lib/api/hooks";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import { StatusBadge } from "@/components/data-display/status-badge";
import { WORKSPACE_NAV } from "./nav-config";
import { ThemeToggle } from "./theme-toggle";

export function Header({ onOpenMobileNav }: { onOpenMobileNav?: () => void }) {
  const pathname = usePathname();
  const currentWorkspace =
    WORKSPACE_NAV.find((item) =>
      item.href === "/" ? pathname === "/" : pathname.startsWith(item.href),
    ) || WORKSPACE_NAV[0];

  const { data: projects, isError: projectsError } = useProjects();
  const { isError: healthError } = useApiHealth();
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);
  const soundEnabled = useWorkspaceStore((s) => s.soundEnabled);
  const { data: detail } = useProjectDetail(selectedProjectId);
  const setSelectedProject = useWorkspaceStore((s) => s.setSelectedProject);
  const setSelectedVersion = useWorkspaceStore((s) => s.setSelectedVersion);
  const toggleSound = useWorkspaceStore((s) => s.toggleSound);

  useEffect(() => {
    if (!projects) return;
    if (projects.length === 0) {
      if (selectedProjectId !== null) setSelectedProject(null);
      return;
    }
    if (!selectedProjectId || !projects.some((p) => p.id === selectedProjectId)) {
      setSelectedProject(projects[0].id);
    }
  }, [projects, selectedProjectId, setSelectedProject]);

  const processedVersions = (detail?.versions || []).filter((v) => v.status === "processed");
  const apiOffline = healthError || projectsError;

  return (
    <header className="sticky top-0 z-20 flex min-h-[var(--header-height)] flex-wrap items-center justify-between gap-3 border-b border-border bg-surface/95 px-4 py-2 backdrop-blur sm:px-5">
      <div className="flex min-w-0 items-center gap-2.5">
        {onOpenMobileNav && (
          <Button
            variant="ghost"
            size="icon"
            onClick={onOpenMobileNav}
            aria-label="Open navigation menu"
            className="size-8 shrink-0 lg:hidden"
          >
            <Menu className="size-4" aria-hidden="true" />
          </Button>
        )}
        <div className="min-w-0">
          <div className="flex items-center gap-2 text-[11px] text-muted-foreground">
            <span className="inline-flex items-center gap-1.5 font-semibold text-primary">
              <BrandMark size={15} variant="favicon-simplified" className="rounded-[3px]" />
              <span>REKA</span>
            </span>
            <span aria-hidden="true">/</span>
            <span className="text-foreground">{currentWorkspace.label}</span>
          </div>
          <h1 className="truncate text-base font-semibold text-foreground">
            {currentWorkspace.description}
          </h1>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div className="flex items-center gap-1.5">
          <FolderKanban className="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
          <label htmlFor="project-switcher" className="sr-only">
            Active project
          </label>
          <Select
            id="project-switcher"
            value={selectedProjectId || ""}
            onChange={(e) => setSelectedProject(e.target.value || null)}
            className="max-w-[260px]"
          >
            {(!projects || projects.length === 0) && <option value="">No projects</option>}
            {(projects || []).map((project) => (
              <option key={project.id} value={project.id}>
                {project.code ? `[${project.code}] ` : ""}
                {project.name}
              </option>
            ))}
          </Select>
        </div>

        <div className="flex items-center gap-1.5">
          <GitBranch className="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
          <label htmlFor="version-switcher" className="sr-only">
            Active model version
          </label>
          <Select
            id="version-switcher"
            value={selectedVersionId || ""}
            onChange={(e) => setSelectedVersion(e.target.value || null)}
            className="max-w-[220px]"
          >
            <option value="">Latest processed</option>
            {processedVersions.map((v) => (
              <option key={v.id} value={v.id}>
                {v.version_label} ({v.ifc_schema || "IFC"})
              </option>
            ))}
          </Select>
        </div>

        <StatusBadge status={apiOffline ? "failed" : "processed"} label={apiOffline ? "API offline" : "API online"} />
        <Button
          variant="ghost"
          size="icon"
          onClick={toggleSound}
          aria-label={soundEnabled ? "Mute notification sounds" : "Enable notification sounds"}
          title={soundEnabled ? "Notification sounds: On" : "Notification sounds: Muted"}
          className="size-8 text-muted-foreground hover:text-foreground"
        >
          {soundEnabled ? (
            <Volume2 className="size-4" aria-hidden="true" />
          ) : (
            <VolumeX className="size-4 opacity-60" aria-hidden="true" />
          )}
        </Button>
        <ThemeToggle />
      </div>
    </header>
  );
}

export function useApiHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: () => apiFetch<{ status: string }>("/api/health"),
    refetchInterval: 30000,
    retry: false,
  });
}
