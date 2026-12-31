"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

interface WorkspaceState {
  selectedProjectId: string | null;
  selectedVersionId: string | null;
  setSelectedProject: (projectId: string | null) => void;
  setSelectedVersion: (versionId: string | null) => void;
}

export const useWorkspaceStore = create<WorkspaceState>()(
  persist(
    (set) => ({
      selectedProjectId: null,
      selectedVersionId: null,
      setSelectedProject: (projectId) =>
        set({ selectedProjectId: projectId, selectedVersionId: null }),
      setSelectedVersion: (versionId) => set({ selectedVersionId: versionId }),
    }),
    {
      name: "reka-workspace-context",
    },
  ),
);
