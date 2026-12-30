"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Building2, CheckCircle2, Plus, Upload } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { StatusBadge } from "@/components/data-display/status-badge";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { useCreateProject, useProcessVersion, useProjects, useUploadIfc } from "@/lib/api/hooks";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import { formatBytes, formatDateTime } from "@/lib/utils/format";
import { useProjectDetail } from "@/lib/api/hooks";

const createProjectSchema = z.object({
  name: z.string().min(2, "Project name must be at least 2 characters").max(200),
  code: z.string().max(64).optional(),
  description: z.string().max(1000).optional(),
});

type CreateProjectForm = z.infer<typeof createProjectSchema>;

const uploadSchema = z.object({
  source_model_identifier: z.string().min(1, "Source model identifier is required (e.g., TowerB_ARC.rvt)"),
  source_application: z.string().min(1, "Source application is required"),
  model_version_label: z.string().optional(),
  discipline: z.string().optional(),
});

type UploadFormValues = z.infer<typeof uploadSchema>;

export function ProjectsWorkspace() {
  const { data: projects, isLoading, isError, refetch } = useProjects();
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const setSelectedProject = useWorkspaceStore((s) => s.setSelectedProject);
  const { data: detail } = useProjectDetail(selectedProjectId);
  const createProject = useCreateProject();
  const uploadIfc = useUploadIfc(selectedProjectId);
  const processVersion = useProcessVersion(selectedProjectId);
  const [showCreate, setShowCreate] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadMessage, setUploadMessage] = useState<string | null>(null);

  const createForm = useForm<CreateProjectForm>({
    resolver: zodResolver(createProjectSchema),
    defaultValues: { name: "", code: "", description: "" },
  });

  const uploadForm = useForm<UploadFormValues>({
    resolver: zodResolver(uploadSchema),
    defaultValues: {
      source_model_identifier: "",
      source_application: "Autodesk Revit 2026",
      model_version_label: "",
      discipline: "Architecture",
    },
  });

  async function onCreateProject(values: CreateProjectForm) {
    const created = await createProject.mutateAsync({
      name: values.name,
      code: values.code || null,
      description: values.description || null,
    });
    setSelectedProject(created.id);
    createForm.reset();
    setShowCreate(false);
  }

  async function onUpload(values: UploadFormValues) {
    setUploadMessage(null);
    if (!selectedFile || !selectedProjectId) return;
    try {
      const result = await uploadIfc.mutateAsync({ file: selectedFile, fields: values });
      setUploadMessage(
        `Accepted "${selectedFile.name}" (${result.model_version.version_label}) with status "${result.status}".`,
      );
      setSelectedFile(null);
      uploadForm.reset({
        ...values,
        model_version_label: "",
      });
    } catch (err) {
      setUploadMessage(err instanceof Error ? err.message : "Upload failed");
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-editorial text-2xl font-medium text-foreground">Projects & BIM Models</h2>
          <p className="text-xs text-muted-foreground">
            Register projects and submit IFC exports into the REKA ingestion pipeline.
          </p>
        </div>
        <Button onClick={() => setShowCreate((v) => !v)} variant={showCreate ? "outline" : "default"}>
          <Plus className="size-4" aria-hidden="true" />
          New Project
        </Button>
      </div>

      {showCreate && (
        <Card>
          <CardHeader>
            <CardTitle>Create Project</CardTitle>
            <CardDescription>Validated with React Hook Form and Zod</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={createForm.handleSubmit(onCreateProject)} className="space-y-4">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <div className="space-y-1.5">
                  <Label htmlFor="proj-name">Project Name *</Label>
                  <Input id="proj-name" placeholder="Horizon Business Park - Tower C" {...createForm.register("name")} />
                  {createForm.formState.errors.name && (
                    <p className="text-xs text-status-error">{createForm.formState.errors.name.message}</p>
                  )}
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="proj-code">Project Code</Label>
                  <Input id="proj-code" placeholder="HBP-C" {...createForm.register("code")} />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="proj-desc">Description</Label>
                  <Input id="proj-desc" placeholder="Commercial tower IFC coordination" {...createForm.register("description")} />
                </div>
              </div>
              {createProject.isError && (
                <p className="text-xs text-status-error">{(createProject.error as Error).message}</p>
              )}
              <Button type="submit" disabled={createProject.isPending}>
                {createProject.isPending ? "Creating..." : "Create Project"}
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      {isLoading ? (
        <p className="text-xs text-muted-foreground">Loading projects…</p>
      ) : isError ? (
        <ErrorState onRetry={() => refetch()} />
      ) : !projects || projects.length === 0 ? (
        <EmptyState
          icon={Building2}
          title="No projects registered yet"
          description="Create a project above to start ingesting IFC models and tracking revisions."
          action={<Button onClick={() => setShowCreate(true)}>Create First Project</Button>}
        />
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
          {projects.map((project) => {
            const active = project.id === selectedProjectId;
            return (
              <button
                key={project.id}
                type="button"
                onClick={() => setSelectedProject(project.id)}
                className={`rounded-lg border p-4 text-start transition-colors ${
                  active
                    ? "border-primary bg-primary/5"
                    : "border-border bg-surface hover:border-primary/40"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="technical-id text-muted-foreground">{project.code || "NO-CODE"}</span>
                  {active && <Badge variant="default">Active</Badge>}
                </div>
                <h3 className="mt-2 text-sm font-semibold text-foreground">{project.name}</h3>
                <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                  {project.description || "No description provided."}
                </p>
                <p className="mt-3 text-[11px] text-muted-foreground">
                  Created {formatDateTime(project.created_at)}
                </p>
              </button>
            );
          })}
        </div>
      )}

      {selectedProjectId && (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Submit IFC Model</CardTitle>
                <CardDescription>Returns HTTP 202 and queues background processing</CardDescription>
              </div>
              <Upload className="size-4 text-primary" aria-hidden="true" />
            </CardHeader>
            <CardContent>
              <form onSubmit={uploadForm.handleSubmit(onUpload)} className="space-y-3.5">
                <div className="space-y-1.5">
                  <Label htmlFor="ifc-file">IFC File (.ifc) *</Label>
                  <Input
                    id="ifc-file"
                    type="file"
                    accept=".ifc"
                    onChange={(e) => {
                      const file = e.target.files?.[0] || null;
                      setSelectedFile(file);
                      if (file && !uploadForm.getValues("source_model_identifier")) {
                        uploadForm.setValue("source_model_identifier", file.name.replace(/\.ifc$/i, ".rvt"));
                      }
                    }}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="src-id">Source Model Identifier *</Label>
                  <Input id="src-id" {...uploadForm.register("source_model_identifier")} />
                  {uploadForm.formState.errors.source_model_identifier && (
                    <p className="text-xs text-status-error">
                      {uploadForm.formState.errors.source_model_identifier.message}
                    </p>
                  )}
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="src-app">Source App</Label>
                    <Input id="src-app" {...uploadForm.register("source_application")} />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="ver-label">Revision Label</Label>
                    <Input id="ver-label" placeholder="Rev 03" {...uploadForm.register("model_version_label")} />
                  </div>
                </div>
                <Button type="submit" className="w-full" disabled={!selectedFile || uploadIfc.isPending}>
                  {uploadIfc.isPending ? "Uploading…" : "Upload & Queue IFC"}
                </Button>
                {uploadMessage && (
                  <p className="rounded border border-border bg-muted p-2.5 text-xs text-foreground">{uploadMessage}</p>
                )}
              </form>
            </CardContent>
          </Card>

          <Card className="xl:col-span-2">
            <CardHeader>
              <div>
                <CardTitle>Linked Models & Revisions</CardTitle>
                <CardDescription>Version history for the active project</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {!detail || detail.models.length === 0 ? (
                <EmptyState
                  icon={Building2}
                  title="No BIM models linked yet"
                  description="Upload an IFC file on the left to create the first model and version."
                />
              ) : (
                detail.models.map((entry) => {
                  const versions = detail.versions
                    .filter((v) => v.model_id === entry.model.id)
                    .sort((a, b) => new Date(b.uploaded_at).getTime() - new Date(a.uploaded_at).getTime());
                  return (
                    <div key={entry.model.id} className="space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <h4 className="text-sm font-semibold text-foreground">{entry.model.name}</h4>
                          <p className="technical-id text-muted-foreground">
                            {entry.model.source_model_identifier}
                            {entry.model.discipline ? ` · ${entry.model.discipline}` : ""}
                          </p>
                        </div>
                        <Badge variant="secondary">{versions.length} versions</Badge>
                      </div>
                      <div className="divide-y divide-border rounded-lg border border-border">
                        {versions.map((v) => (
                          <div key={v.id} className="flex flex-wrap items-center justify-between gap-3 px-3 py-2.5">
                            <div className="min-w-0">
                              <p className="text-xs font-medium text-foreground">{v.version_label}</p>
                              <p className="technical-id text-muted-foreground">
                                {v.file_name}
                                {v.file_size_bytes ? ` · ${formatBytes(v.file_size_bytes)}` : ""}
                              </p>
                            </div>
                            <div className="flex items-center gap-2">
                              <StatusBadge status={v.status} />
                              {(v.status === "queued" || v.status === "failed") && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => processVersion.mutate(v.id)}
                                  disabled={processVersion.isPending}
                                >
                                  <CheckCircle2 className="size-3.5" aria-hidden="true" />
                                  Process Now
                                </Button>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  );
                })
              )}
              <p className="text-[11px] text-muted-foreground">
                Note: without Redis, local development processes uploads in background API threads. In Docker Compose,
                jobs are processed by the dedicated worker service.
              </p>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
