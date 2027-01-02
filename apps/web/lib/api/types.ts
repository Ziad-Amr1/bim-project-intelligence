export interface Project {
  id: string;
  name: string;
  code: string | null;
  description: string | null;
  created_at: string;
  updated_at?: string;
}

export interface ProjectDetail {
  project: Project;
  models: ModelWithVersions[];
  versions: ModelVersion[];
}

export interface ModelInfo {
  id: string;
  project_id: string;
  name: string;
  source_model_identifier: string;
  discipline: string | null;
  created_at: string;
}

export interface ModelWithVersions {
  model: ModelInfo;
  versions: ModelVersion[];
}

export interface ModelVersion {
  id: string;
  model_id: string;
  version_label: string;
  source_application: string;
  ifc_schema: string | null;
  export_configuration?: string | null;
  file_name: string;
  file_size_bytes?: number;
  file_hash?: string;
  status: "queued" | "processing" | "processed" | "failed" | string;
  progress: number;
  processing_error?: string | null;
  processing_warnings?: string[];
  uploaded_at: string;
  processed_at: string | null;
}

export interface UploadIfcResponse {
  model_version_id: string;
  status: string;
  message: string;
  model_version: ModelVersion;
}

export interface ModelVersionSummary {
  id: string;
  model_id: string;
  version_label: string;
  source_application: string;
  ifc_schema: string | null;
  status: string;
  progress: number;
  file_name: string;
  uploaded_at: string;
  processed_at: string | null;
}

export interface OverviewKpis {
  total_elements: number;
  total_types: number;
  levels_count: number;
  total_area_m2: number;
  total_volume_m3: number;
  doors_count: number;
  windows_count: number;
  walls_count: number;
  completeness_percent: number;
  missing_properties_elements: number;
  quality_findings_total: number;
  quality_errors: number;
  quality_warnings: number;
  quality_info: number;
}

export interface CategoryStat {
  category: string;
  count: number;
  share_percent: number;
  area_m2: number | null;
}

export interface LevelStat {
  level: string;
  count: number;
}

export interface MaterialStat {
  material: string;
  element_count: number;
}

export interface RuleStat {
  rule_id: string;
  severity: string;
  count: number;
}

export interface ProjectOverview {
  project_id: string;
  project_name: string;
  project_code: string | null;
  models_count: number;
  versions_count: number;
  selected_version: ModelVersionSummary | null;
  kpis: OverviewKpis;
  elements_by_category: CategoryStat[];
  elements_by_level: LevelStat[];
  materials: MaterialStat[];
  findings_by_rule: RuleStat[];
  recent_versions: ModelVersionSummary[];
}

export interface PropertyItem {
  pset_name: string;
  name: string;
  value: string | number | boolean | null;
  data_type: string;
  unit: string | null;
  source_path: string | null;
}

export interface SpatialLocation {
  x: number;
  y: number;
  z: number;
  min_x: number | null;
  min_y: number | null;
  min_z: number | null;
  max_x: number | null;
  max_y: number | null;
  max_z: number | null;
  source: string;
}

export interface ElementItem {
  id: string;
  global_id: string;
  ifc_entity_type: string;
  category: string;
  name: string | null;
  object_type?: string | null;
  type_name: string | null;
  level_name: string | null;
  is_external: boolean | null;
  material_names: string[];
  properties: PropertyItem[];
  spatial?: SpatialLocation | null;
}

export interface ElementListResponse {
  model_version_id: string;
  total: number;
  limit: number;
  offset: number;
  items: ElementItem[];
}

export interface QuantityItem {
  id: string;
  element_id: string;
  element_global_id: string;
  element_category: string;
  name: string;
  kind: string;
  value: number;
  unit: string;
  source_type: string;
  qset_name: string | null;
  is_estimated: boolean;
}

export interface QuantityReport {
  model_version_id: string;
  total_items: number;
  totals_by_kind: Record<string, number>;
  items: QuantityItem[];
}

export interface QualityFinding {
  id: string;
  model_version_id: string;
  element_id: string | null;
  element_global_id: string | null;
  rule_id: string;
  severity: "error" | "warning" | "info" | string;
  category: string;
  message: string;
  status: string;
  details: Record<string, unknown>;
  detected_at: string;
}

export interface QualityReport {
  model_version_id: string;
  total: number;
  by_severity: Record<string, number>;
  items: QualityFinding[];
}

export interface SpatialElementSummary {
  id: string;
  global_id: string;
  category: string;
  name: string | null;
  level_name: string | null;
  spatial: SpatialLocation;
}

export interface SpatialIssueItem {
  finding_id: string;
  rule_id: string;
  severity: "error" | "warning" | "info" | string;
  category: string;
  message: string;
  status: string;
  element_global_id: string | null;
  element_name: string | null;
  element_category: string | null;
  level_name: string | null;
  spatial: SpatialLocation | null;
}

export interface SpatialIssuesResponse {
  model_version_id: string;
  located_count: number;
  unlocated_count: number;
  elements_with_spatial_count: number;
  elements: SpatialElementSummary[];
  located_issues: SpatialIssueItem[];
  unlocated_issues: SpatialIssueItem[];
}

export interface FieldDiff {
  field: string;
  old_value: string | null;
  new_value: string | null;
}

export interface ElementChange {
  global_id: string;
  change_type: "added" | "removed" | "changed" | string;
  category: string | null;
  changed_fields: string[];
  field_diffs?: FieldDiff[];
}

export interface VersionComparison {
  base_version_id: string;
  target_version_id: string;
  added_count: number;
  removed_count: number;
  changed_count: number;
  unchanged_count: number;
  changes: ElementChange[];
}

export interface ProjectCreatePayload {
  name: string;
  code?: string | null;
  description?: string | null;
}
