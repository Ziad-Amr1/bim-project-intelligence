"use client";

import { usePathname } from "next/navigation";
import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { FolderKanban, GitBranch } from "lucide-react";

import { BrandMark } from "@/components/brand/brand-logo";
import { Select } from "@/components/ui/select";
import { apiFetch } from "@/lib/api/client";
import { useProjectDetail, useProjects } from "@/lib/api/hooks";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import { StatusBadge } from "@/components/data-display/status-badge";
import { WORKSPACE_NAV } from "./nav-config";
import { ThemeToggle } from "./theme-toggle";

export function Header() {
  const pathname = usePathname();
  const currentWorkspace =
    WORKSPACE_NAV.find((item) =>
      item.href === "/" ? pathname === "/" : pathname.startsWith(item.href),
    ) || WORKSPACE_NAV[0];

  const { data: projects, isError } = useProjects();
  const { data: detail } = useProjectDetail(useWorkspaceStore((s) => s.selectedProjectId));
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const selectedVersionId = useWorkspaceStore((s) => s.selectedVersionId);
  const setSelectedProject = useWorkspaceStore((s) => s.setSelectedProject);
  const setSelectedVersion = useWorkspaceStore((s) => s.setSelectedVersion);

  useEffect(() => {
    if (!projects || projects.length === 0) return;
    if (!selectedProjectId || !projects.some((p) => p.id === selectedProjectId)) {
      setSelectedProject(projects[0].id);
    }
  }, [projects, selectedProjectId, setSelectedProject]);

  const processedVersions = (detail?.versions || []).filter((v) => v.status === "processed");

  return (
    <header className="sticky top-0 z-20 flex min-h-[var(--header-height)] flex-wrap items-center justify-between gap-3 border-b border-border bg-surface/95 px-5 py-2 backdrop-blur">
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

      <div className="flex flex-wrap items-center gap-2.5">
        <div className="flex items-center gap-1.5">
          <FolderKanban className="size-3.5 text-muted-foreground" aria-hidden="true" />
          <label htmlFor="project-switcher" className="sr-only">
            Active project
          </label>
          <Select
            id="project-switcher"
            value={selectedProjectId || ""}
            onChange={(e) => setSelectedProject(e.target.value || null)}
            className="max-w-[230px]"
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
          <GitBranch className="size-3.5 text-muted-foreground" aria-hidden="true" />
          <label htmlFor="version-switcher" className="sr-only">
            Active model version
          </label>
          <Select
            id="version-switcher"
            value={selectedVersionId || ""}
            onChange={(e) => setSelectedVersion(e.target.value || null)}
            className="max-w-[210px]"
          >
            <option value="">Latest processed</option>
            {processedVersions.map((v) => (
              <option key={v.id} value={v.id}>
                {v.version_label} ({v.ifc_schema || "IFC"})
              </option>
            ))}
          </Select>
        </div>

        <StatusBadge status={isError ? "failed" : "processed"} label={isError ? "API offline" : "API online"} />
        <ThemeToggle />
      </div>
    </header>
  );
}

export function useApiHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: () => apiFetch<{ status: string }>("/health"),
    refetchInterval: 30000,
    retry: false,
  });
}
