"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiBaseUrl, ApiError, apiFetch } from "./client";
import type {
  ElementListResponse,
  ModelVersion,
  Project,
  ProjectCreatePayload,
  ProjectDetail,
  ProjectOverview,
  QualityReport,
  QuantityReport,
  SpatialIssuesResponse,
  UploadIfcResponse,
  VersionComparison,
} from "./types";

export function useProjects() {
  return useQuery({
    queryKey: ["projects"],
    queryFn: () => apiFetch<Project[]>("/api/v1/projects"),
  });
}

export function useCreateProject() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ProjectCreatePayload) =>
      apiFetch<Project>("/api/v1/projects", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
    },
  });
}

export function useDeleteProject() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (projectId: string) =>
      apiFetch<void>(`/api/v1/projects/${projectId}`, {
        method: "DELETE",
      }),
    onSuccess: (_data, projectId) => {
      queryClient.removeQueries({ queryKey: ["project", projectId] });
      queryClient.removeQueries({ queryKey: ["project-overview", projectId] });
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["project"] });
      queryClient.invalidateQueries({ queryKey: ["project-overview"] });
      queryClient.invalidateQueries({ queryKey: ["elements"] });
      queryClient.invalidateQueries({ queryKey: ["quantities"] });
      queryClient.invalidateQueries({ queryKey: ["quality-findings"] });
      queryClient.invalidateQueries({ queryKey: ["compare"] });
    },
  });
}

export function useProjectDetail(projectId: string | null) {
  return useQuery({
    queryKey: ["project", projectId],
    queryFn: () => apiFetch<ProjectDetail>(`/api/v1/projects/${projectId}`),
    enabled: Boolean(projectId),
  });
}

export function useProjectOverview(projectId: string | null, modelVersionId?: string | null) {
  const suffix = modelVersionId ? `?model_version_id=${modelVersionId}` : "";
  return useQuery({
    queryKey: ["project-overview", projectId, modelVersionId ?? "latest"],
    queryFn: () =>
      apiFetch<ProjectOverview>(`/api/v1/projects/${projectId}/overview${suffix}`),
    enabled: Boolean(projectId),
  });
}

export function useElements(
  modelVersionId: string | null,
  params: { category?: string; level?: string; search?: string; limit?: number; offset?: number } = {},
) {
  const searchParams = new URLSearchParams();
  if (params.category) searchParams.set("category", params.category);
  if (params.level) searchParams.set("level", params.level);
  if (params.search) searchParams.set("search", params.search);
  searchParams.set("limit", String(params.limit ?? 200));
  searchParams.set("offset", String(params.offset ?? 0));
  return useQuery({
    queryKey: ["elements", modelVersionId, params],
    queryFn: () =>
      apiFetch<ElementListResponse>(
        `/api/v1/model-versions/${modelVersionId}/elements?${searchParams.toString()}`,
      ),
    enabled: Boolean(modelVersionId),
  });
}

export function useQuantities(
  modelVersionId: string | null,
  params: { kind?: string; category?: string } = {},
) {
  const searchParams = new URLSearchParams();
  if (params.kind) searchParams.set("kind", params.kind);
  if (params.category) searchParams.set("category", params.category);
  const qs = searchParams.toString();
  return useQuery({
    queryKey: ["quantities", modelVersionId, params],
    queryFn: () =>
      apiFetch<QuantityReport>(
        `/api/v1/model-versions/${modelVersionId}/quantities${qs ? `?${qs}` : ""}`,
      ),
    enabled: Boolean(modelVersionId),
  });
}

export function useQualityFindings(
  modelVersionId: string | null,
  params: { severity?: string } = {},
) {
  const qs = params.severity ? `?severity=${params.severity}` : "";
  return useQuery({
    queryKey: ["quality-findings", modelVersionId, params.severity ?? "all"],
    queryFn: () =>
      apiFetch<QualityReport>(`/api/v1/model-versions/${modelVersionId}/quality-findings${qs}`),
    enabled: Boolean(modelVersionId),
  });
}

export function useSpatialIssues(modelVersionId: string | null) {
  return useQuery({
    queryKey: ["spatial-issues", modelVersionId],
    queryFn: () =>
      apiFetch<SpatialIssuesResponse>(`/api/v1/model-versions/${modelVersionId}/spatial-issues`),
    enabled: Boolean(modelVersionId),
  });
}

export function useCompareVersions(baseId: string | null, targetId: string | null) {
  return useQuery({
    queryKey: ["compare", baseId, targetId],
    queryFn: () =>
      apiFetch<VersionComparison>(`/api/v1/model-versions/${baseId}/compare/${targetId}`),
    enabled: Boolean(baseId && targetId && baseId !== targetId),
  });
}

export function useUploadIfc(projectId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      file,
      fields,
      onProgress,
    }: {
      file: File;
      fields: {
        source_model_identifier: string;
        source_application?: string;
        model_version_label?: string;
        discipline?: string;
        idempotency_key?: string;
      };
      onProgress?: (percent: number) => void;
    }) => {
      const form = new FormData();
      form.append("file", file);
      form.append("source_model_identifier", fields.source_model_identifier);
      form.append("source_application", fields.source_application || "Revit");
      if (fields.model_version_label) form.append("model_version_label", fields.model_version_label);
      if (fields.discipline) form.append("discipline", fields.discipline);
      form.append("idempotency_key", fields.idempotency_key || crypto.randomUUID());

      if (!onProgress || typeof XMLHttpRequest === "undefined") {
        return apiFetch<UploadIfcResponse>(`/api/v1/projects/${projectId}/models`, {
          method: "POST",
          body: form,
        });
      }

      return new Promise<UploadIfcResponse>((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", `${apiBaseUrl()}/api/v1/projects/${projectId}/models`);
        xhr.upload.onprogress = (event) => {
          if (event.lengthComputable && event.total > 0) {
            onProgress(Math.min(100, Math.round((event.loaded / event.total) * 100)));
          }
        };
        xhr.onload = () => {
          let parsed: unknown = null;
          try {
            parsed = JSON.parse(xhr.responseText);
          } catch {
            parsed = null;
          }
          if (xhr.status >= 200 && xhr.status < 300) {
            onProgress(100);
            resolve(parsed as UploadIfcResponse);
          } else {
            const detail =
              parsed && typeof parsed === "object" && "detail" in parsed
                ? String((parsed as { detail?: unknown }).detail)
                : `Upload failed with status ${xhr.status}`;
            reject(new ApiError(detail, xhr.status));
          }
        };
        xhr.onerror = () => reject(new ApiError("Network error while uploading IFC file", 0));
        xhr.send(form);
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["project", projectId] });
      queryClient.invalidateQueries({ queryKey: ["project-overview", projectId] });
    },
  });
}

export function useProcessVersion(projectId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (versionId: string) =>
      apiFetch<ModelVersion>(`/api/v1/model-versions/${versionId}/process`, { method: "POST" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["project", projectId] });
      queryClient.invalidateQueries({ queryKey: ["project-overview", projectId] });
      queryClient.invalidateQueries({ queryKey: ["elements"] });
      queryClient.invalidateQueries({ queryKey: ["quantities"] });
      queryClient.invalidateQueries({ queryKey: ["quality-findings"] });
    },
  });
}
