"use client";

import { useRef, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AlertCircle, AlertTriangle, Building2, Check, CheckCircle2, FileCode2, Layers, Plus, Trash2, Upload, X } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { StatusBadge } from "@/components/data-display/status-badge";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { ConnectedSteps, type ProgressStep } from "@/components/motion/connected-steps";
import { HoldToConfirmButton } from "@/components/motion/hold-to-confirm-button";
import { ParticleBurst } from "@/components/motion/particle-burst";
import { ProjectCardSkeleton } from "@/components/motion/skeleton";
import { SwipeActionCard } from "@/components/motion/swipe-action-card";
import {
  useCreateProject,
  useDeleteProject,
  useProcessVersion,
  useProjectDetail,
  useProjects,
  useUploadIfc,
} from "@/lib/api/hooks";
import type { Project } from "@/lib/api/types";
import { toast } from "@/lib/store/toast-store";
import { useWorkspaceStore } from "@/lib/store/workspace-store";
import { cn } from "@/lib/utils/cn";
import { formatBytes, formatDateTime } from "@/lib/utils/format";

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

interface UploadFeedback {
  tone: "success" | "error";
  text: string;
}

export function ProjectsWorkspace() {
  const { data: projects, isLoading, isError, refetch } = useProjects();
  const selectedProjectId = useWorkspaceStore((s) => s.selectedProjectId);
  const setSelectedProject = useWorkspaceStore((s) => s.setSelectedProject);
  const { data: detail } = useProjectDetail(selectedProjectId);
  const createProject = useCreateProject();
  const deleteProject = useDeleteProject();
  const uploadIfc = useUploadIfc(selectedProjectId);
  const processVersion = useProcessVersion(selectedProjectId);
  const [showCreate, setShowCreate] = useState(false);
  const [projectToDelete, setProjectToDelete] = useState<Project | null>(null);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [uploadFeedback, setUploadFeedback] = useState<UploadFeedback | null>(null);
  const [celebrateTick, setCelebrateTick] = useState(0);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const selectedFile = selectedFiles[0] ?? null;

  const createForm = useForm<CreateProjectForm>({
    resolver: zodResolver(createProjectSchema),
    mode: "onTouched",
    reValidateMode: "onChange",
    defaultValues: { name: "", code: "", description: "" },
  });

  const uploadForm = useForm<UploadFormValues>({
    resolver: zodResolver(uploadSchema),
    mode: "onTouched",
    reValidateMode: "onChange",
    defaultValues: {
      source_model_identifier: "",
      source_application: "Autodesk Revit 2026",
      model_version_label: "",
      discipline: "Architecture",
    },
  });

  function handleFilesPicked(fileList: FileList | File[] | null) {
    setUploadFeedback(null);
    if (!fileList || fileList.length === 0) {
      setSelectedFiles([]);
      return;
    }
    const arr = Array.from(fileList);
    const valid = arr.filter((f) => f.name.toLowerCase().endsWith(".ifc"));
    if (valid.length === 0) {
      setUploadFeedback({
        tone: "error",
        text: `"${arr[0].name}" is not an .ifc file. Please select an IFC2x3 or IFC4 export.`,
      });
      return;
    }
    setSelectedFiles(valid);
    if (!uploadForm.getValues("source_model_identifier")) {
      uploadForm.setValue("source_model_identifier", valid[0].name.replace(/\.ifc$/i, ".rvt"), {
        shouldValidate: true,
        shouldTouch: true,
      });
    }
  }

  function clearSelectedFile() {
    setSelectedFiles([]);
    setUploadProgress(0);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  async function onCreateProject(values: CreateProjectForm) {
    try {
      const created = await createProject.mutateAsync({
        name: values.name,
        code: values.code || null,
        description: values.description || null,
      });
      setSelectedProject(created.id);
      createForm.reset();
      setShowCreate(false);
      setCelebrateTick((n) => n + 1);
      toast.success("Project created", {
        description: `"${created.name}" is now active.`,
      });
    } catch (err) {
      toast.error("Could not create project", {
        description: err instanceof Error ? err.message : "Unexpected error",
      });
    }
  }

  async function onConfirmDeleteProject() {
    if (!projectToDelete) return;
    const target = projectToDelete;
    try {
      await deleteProject.mutateAsync(target.id);
      if (selectedProjectId === target.id) {
        const remaining = (projects || []).filter((p) => p.id !== target.id);
        setSelectedProject(remaining[0]?.id ?? null);
      }
      setProjectToDelete(null);
      toast.success("Project deleted", {
        description: `"${target.name}" and all linked models were permanently removed.`,
      });
    } catch (err) {
      toast.error("Failed to delete project", {
        description: err instanceof Error ? err.message : "Unexpected error",
      });
    }
  }

  async function onUpload(values: UploadFormValues) {
    setUploadFeedback(null);
    if (selectedFiles.length === 0 || !selectedProjectId) return;
    setUploadProgress(0);
    try {
      let queuedCount = 0;
      let lastLabel = "";
      for (const file of selectedFiles) {
        const result = await uploadIfc.mutateAsync({
          file,
          fields: {
            ...values,
            source_model_identifier:
              selectedFiles.length > 1 ? file.name.replace(/\.ifc$/i, ".rvt") : values.source_model_identifier,
          },
          onProgress: setUploadProgress,
        });
        queuedCount += 1;
        lastLabel = result.model_version.version_label;
      }
      const msg =
        queuedCount === 1
          ? `Queued "${selectedFiles[0].name}" (${lastLabel}) for automated extraction.`
          : `Queued ${queuedCount} IFC files for automated extraction.`;
      setUploadFeedback({ tone: "success", text: msg });
      setCelebrateTick((n) => n + 1);
      toast.success("IFC upload queued", { description: msg });
      clearSelectedFile();
      uploadForm.reset({
        ...values,
        model_version_label: "",
      });
    } catch (err) {
      setUploadProgress(0);
      const errMsg = err instanceof Error ? err.message : "Upload failed. Please verify the file and try again.";
      setUploadFeedback({ tone: "error", text: errMsg });
      toast.error("IFC upload failed", { description: errMsg });
    }
  }

  const uploadSteps: ProgressStep[] = [
    {
      id: "select",
      label: "Select IFC",
      detail: selectedFiles.length > 0 ? `${selectedFiles.length} file${selectedFiles.length > 1 ? "s" : ""}` : "Waiting",
      status: selectedFiles.length > 0 || uploadFeedback?.tone === "success" ? "completed" : "active",
    },
    {
      id: "upload",
      label: "Upload",
      detail: uploadIfc.isPending ? `${uploadProgress}%` : uploadFeedback?.tone === "success" ? "Sent" : "Ready",
      status: uploadIfc.isPending
        ? "active"
        : uploadFeedback?.tone === "error"
          ? "failed"
          : uploadFeedback?.tone === "success"
            ? "completed"
            : "upcoming",
    },
    {
      id: "extract",
      label: "Extract",
      detail: uploadFeedback?.tone === "success" ? "Queued" : "Pending",
      status: uploadFeedback?.tone === "success" ? "completed" : "upcoming",
    },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold tracking-tight text-foreground">Projects & BIM Models</h2>
          <p className="text-xs text-muted-foreground">
            Register projects and upload IFC exports for automated model extraction and quality checks.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <ParticleBurst trigger={celebrateTick} />
          <Button onClick={() => setShowCreate((v) => !v)} variant={showCreate ? "outline" : "default"}>
            <Plus className="size-4" aria-hidden="true" />
            New Project
          </Button>
        </div>
      </div>

      {showCreate && (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Create Project</CardTitle>
              <CardDescription>Add a new building or infrastructure project to track IFC models</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <form onSubmit={createForm.handleSubmit(onCreateProject)} className="space-y-4">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <Label htmlFor="proj-name">Project Name *</Label>
                    {createForm.formState.touchedFields.name && !createForm.formState.errors.name && createForm.watch("name").length >= 2 && (
                      <span className="reka-pop-in inline-flex items-center gap-1 text-[11px] text-status-success">
                        <Check className="size-3" aria-hidden="true" /> Valid
                      </span>
                    )}
                  </div>
                  <Input
                    id="proj-name"
                    placeholder="Horizon Business Park - Tower C"
                    aria-invalid={Boolean(createForm.formState.errors.name)}
                    aria-describedby={createForm.formState.errors.name ? "proj-name-err" : undefined}
                    {...createForm.register("name")}
                  />
                  {createForm.formState.errors.name && (
                    <p id="proj-name-err" role="alert" className="reka-pop-in text-xs text-status-error">
                      {createForm.formState.errors.name.message}
                    </p>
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
                <p role="alert" className="text-xs text-status-error">
                  {(createProject.error as Error).message}
                </p>
              )}
              <Button type="submit" disabled={createProject.isPending}>
                {createProject.isPending ? "Creating..." : "Create Project"}
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      {isLoading ? (
        <ProjectCardSkeleton count={3} />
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
        <div className="reka-fade-in grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
          {projects.map((project) => {
            const active = project.id === selectedProjectId;
            return (
              <SwipeActionCard
                key={project.id}
                onAction={() => setProjectToDelete(project)}
                actionLabel="Delete"
              >
              <div
                role="button"
                tabIndex={0}
                onClick={() => setSelectedProject(project.id)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setSelectedProject(project.id);
                  }
                }}
                className={cn(
                  "group relative cursor-pointer rounded-lg border p-4 text-start transition-colors duration-[var(--motion-fast)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  active
                    ? "border-primary bg-primary/5"
                    : "border-border bg-surface hover:border-primary/40",
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="technical-id text-muted-foreground">{project.code || "NO-CODE"}</span>
                  <div className="flex items-center gap-1.5">
                    {active && <Badge variant="default">Active</Badge>}
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setProjectToDelete(project);
                      }}
                      aria-label={`Delete project ${project.name}`}
                      title={`Delete ${project.name}`}
                      className="inline-flex size-7 items-center justify-center rounded text-muted-foreground transition-colors hover:bg-status-error/15 hover:text-status-error focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    >
                      <Trash2 className="size-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>
                <h3 className="mt-2 text-sm font-semibold text-foreground">{project.name}</h3>
                <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                  {project.description || "No description provided."}
                </p>
                <p className="mt-3 text-[11px] text-muted-foreground">
                  Created {formatDateTime(project.created_at)}
                </p>
              </div>
              </SwipeActionCard>
            );
          })}
        </div>
      )}

      {selectedProjectId && (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Upload IFC Model</CardTitle>
                <CardDescription>Supports IFC2x3 and IFC4 files exported from Revit, ArchiCAD, or Tekla</CardDescription>
              </div>
              <Upload className="size-4 text-primary" aria-hidden="true" />
            </CardHeader>
            <CardContent>
              <form onSubmit={uploadForm.handleSubmit(onUpload)} className="space-y-3.5">
                <ConnectedSteps steps={uploadSteps} className="pb-1" />
                <div className="space-y-1.5">
                  <Label htmlFor="ifc-file">IFC File(s) (.ifc) *</Label>
                  <input
                    ref={fileInputRef}
                    id="ifc-file"
                    type="file"
                    accept=".ifc"
                    multiple
                    className="sr-only"
                    onChange={(e) => handleFilesPicked(e.target.files)}
                  />
                  {selectedFile ? (
                    <div className="relative">
                      {selectedFiles.length > 1 && (
                        <>
                          <div
                            aria-hidden="true"
                            className="absolute inset-x-3 -bottom-1.5 h-3 rounded-b-lg border border-primary/25 bg-primary/5"
                          />
                          <div
                            aria-hidden="true"
                            className="absolute inset-x-1.5 -bottom-0.5 h-2 rounded-b-lg border border-primary/35 bg-surface"
                          />
                        </>
                      )}
                      <div className="reka-pop-in relative flex items-center justify-between gap-2 rounded-lg border border-primary/40 bg-primary/5 px-3 py-2.5">
                        <div className="flex min-w-0 items-center gap-2.5">
                          {selectedFiles.length > 1 ? (
                            <Layers className="size-4 shrink-0 text-primary" aria-hidden="true" />
                          ) : (
                            <FileCode2 className="size-4 shrink-0 text-primary" aria-hidden="true" />
                          )}
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5">
                              <p className="truncate text-xs font-medium text-foreground">
                                {selectedFiles.length > 1
                                  ? `${selectedFiles.length} IFC files stacked`
                                  : selectedFile.name}
                              </p>
                              {selectedFiles.length > 1 && (
                                <Badge variant="default" className="px-1.5 py-0 text-[10px]">
                                  {selectedFiles.length}
                                </Badge>
                              )}
                            </div>
                            <p className="technical-id truncate text-[11px] text-muted-foreground">
                              {selectedFiles.length > 1
                                ? `${selectedFile.name} + ${selectedFiles.length - 1} more · ${formatBytes(
                                    selectedFiles.reduce((acc, f) => acc + f.size, 0),
                                  )}`
                                : formatBytes(selectedFile.size)}
                            </p>
                          </div>
                        </div>
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          className="size-7 shrink-0"
                          onClick={clearSelectedFile}
                          aria-label="Remove selected files"
                        >
                          <X className="size-3.5" aria-hidden="true" />
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <div
                      role="button"
                      tabIndex={0}
                      onClick={() => fileInputRef.current?.click()}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          fileInputRef.current?.click();
                        }
                      }}
                      onDragOver={(e) => {
                        e.preventDefault();
                        setIsDragging(true);
                      }}
                      onDragLeave={() => setIsDragging(false)}
                      onDrop={(e) => {
                        e.preventDefault();
                        setIsDragging(false);
                        handleFilesPicked(e.dataTransfer.files);
                      }}
                      className={cn(
                        "flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed px-4 py-5 text-center transition-all duration-[var(--motion-standard)] ease-[var(--ease-out)]",
                        isDragging
                          ? "scale-[1.01] border-primary bg-primary/10 ring-2 ring-primary/25"
                          : "border-border bg-elevated/60 hover:border-primary/50 hover:bg-elevated",
                      )}
                    >
                      <Upload className="mb-1.5 size-5 text-primary" aria-hidden="true" />
                      <p className="text-xs font-medium text-foreground">
                        Drop one or more IFC files here or <span className="text-primary underline">browse</span>
                      </p>
                      <p className="mt-0.5 text-[11px] text-muted-foreground">.ifc up to 500 MB each</p>
                    </div>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="src-id">Source Model Identifier *</Label>
                  <Input
                    id="src-id"
                    placeholder="TowerB_Arch.rvt"
                    {...uploadForm.register("source_model_identifier")}
                  />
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

                {uploadIfc.isPending && (
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between text-[11px] text-muted-foreground">
                      <span>Uploading IFC file…</span>
                      <span className="metric-value">{uploadProgress}%</span>
                    </div>
                    <Progress value={uploadProgress} />
                  </div>
                )}

                <Button type="submit" className="w-full" disabled={!selectedFile || uploadIfc.isPending}>
                  {uploadIfc.isPending ? `Uploading (${uploadProgress}%)…` : "Upload & Queue IFC"}
                </Button>

                {uploadFeedback && (
                  <div
                    role={uploadFeedback.tone === "error" ? "alert" : "status"}
                    className={cn(
                      "flex items-start gap-2 rounded-md border p-2.5 text-xs",
                      uploadFeedback.tone === "error"
                        ? "border-status-error/30 bg-status-error/10 text-status-error"
                        : "border-success/30 bg-success/10 text-success",
                    )}
                  >
                    {uploadFeedback.tone === "error" ? (
                      <AlertCircle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                    ) : (
                      <CheckCircle2 className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                    )}
                    <span>{uploadFeedback.text}</span>
                  </div>
                )}
              </form>
            </CardContent>
          </Card>

          <Card className="xl:col-span-2">
            <CardHeader>
              <div>
                <CardTitle>Linked Models & Revisions</CardTitle>
                <CardDescription>Version history and ingestion status for the active project</CardDescription>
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
                        <Badge variant="secondary">
                          {versions.length} {versions.length === 1 ? "version" : "versions"}
                        </Badge>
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
            </CardContent>
          </Card>
        </div>
      )}
      <Dialog.Root
        open={Boolean(projectToDelete)}
        onOpenChange={(open) => {
          if (!open && !deleteProject.isPending) setProjectToDelete(null);
        }}
      >
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[1px]" />
          <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-full max-w-md -translate-x-1/2 -translate-y-1/2 rounded-xl border border-border bg-surface p-6 shadow-modal focus:outline-none">
            <div className="flex items-start gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-status-error/30 bg-status-error/10 text-status-error">
                <AlertTriangle className="size-4" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <Dialog.Title className="text-base font-semibold text-foreground">
                  Delete Project
                </Dialog.Title>
                <Dialog.Description className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                  Are you sure you want to permanently delete{" "}
                  <strong className="text-foreground">{projectToDelete?.name}</strong>
                  {projectToDelete?.code ? ` (${projectToDelete.code})` : ""}? This will remove all
                  linked BIM models, revisions, elements, quantities, and quality findings. This
                  action cannot be undone.
                </Dialog.Description>
              </div>
            </div>
            <div className="mt-6 flex items-center justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={deleteProject.isPending}
                onClick={() => setProjectToDelete(null)}
              >
                Cancel
              </Button>
              <HoldToConfirmButton
                disabled={deleteProject.isPending}
                onConfirm={onConfirmDeleteProject}
                durationMs={1100}
                holdingLabel="Keep holding to delete…"
                ariaLabel={`Hold to permanently delete project ${projectToDelete?.name || ""}`}
              >
                <Trash2 className="size-3.5" aria-hidden="true" />
                {deleteProject.isPending ? "Deleting…" : "Hold to Delete Project"}
              </HoldToConfirmButton>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
