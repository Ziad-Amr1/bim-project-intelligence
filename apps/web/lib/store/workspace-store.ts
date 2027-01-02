"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

interface WorkspaceState {
  selectedProjectId: string | null;
  selectedVersionId: string | null;
  soundEnabled: boolean;
  setSelectedProject: (projectId: string | null) => void;
  setSelectedVersion: (versionId: string | null) => void;
  setSoundEnabled: (enabled: boolean) => void;
  toggleSound: () => void;
}

export const useWorkspaceStore = create<WorkspaceState>()(
  persist(
    (set) => ({
      selectedProjectId: null,
      selectedVersionId: null,
      soundEnabled: true,
      setSelectedProject: (projectId) =>
        set({ selectedProjectId: projectId, selectedVersionId: null }),
      setSelectedVersion: (versionId) => set({ selectedVersionId: versionId }),
      setSoundEnabled: (enabled) => set({ soundEnabled: enabled }),
      toggleSound: () => set((state) => ({ soundEnabled: !state.soundEnabled })),
    }),
    {
      name: "reka-workspace-context",
    },
  ),
);
