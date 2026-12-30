# Data Model

## 1. Purpose

This document defines the canonical data model for BIM Project Intelligence. The goal is to convert IFC model content into a structured, queryable, versioned, and traceable data foundation.

The database is **not** a blob store for IFC files. Raw IFC files are stored in object storage; extracted and normalized data is stored in PostgreSQL.

## 2. Data Modeling Principles

1. **Canonical over raw** — store normalized entities for queries and analytics.
2. **Hybrid schema** — use relational tables for core entities and JSONB for flexible/unknown properties.
3. **Version everything important** — every extracted fact belongs to a model version.
4. **Preserve identity** — keep IFC `GlobalId` to track elements across versions.
5. **Traceability** — store source, unit, extraction method, and timestamps for measurable values.
6. **Immutability of source** — original IFC files are never modified.
7. **Idempotent ingestion** — reprocessing the same submission should not create duplicate logical records.

## 3. Storage Strategy

| Data Type | Storage | Reason |
|---|---|---|
| Raw IFC files | Object storage (S3/MinIO) | Large immutable artifacts |
| Generated reports/exports | Object storage | Downloadable artifacts |
| Core entities and relations | PostgreSQL tables | Integrity, joins, indexing, transactions |
| Flexible IFC properties/attributes | PostgreSQL JSONB | Variable property sets across models |
| Processing metadata/logs | PostgreSQL (+ log system) | Queryable status and audits |

## 4. Core Entities

### 4.1 Project & Model Management

#### `projects`
Represents a managed project.

Suggested fields:
- `id` (UUID, PK)
- `name`
- `code` (optional)
- `description`
- `created_at`, `updated_at`

#### `models`
Represents a logical model under a project (e.g., Architectural, Structural).

Suggested fields:
- `id` (UUID, PK)
- `project_id` (FK -> projects)
- `name`
- `discipline` (optional)
- `source_system` (optional)
- `created_at`

#### `model_versions`
Represents a specific uploaded/exported version of a model.

Suggested fields:
- `id` (UUID, PK)
- `model_id` (FK -> models)
- `version_label`
- `source_application`
- `ifc_schema` (e.g., IFC2X3, IFC4, IFC4X3)
- `ifc_file_uri`
- `file_hash`
- `idempotency_key` (unique per model/source)
- `status` (`queued`, `processing`, `processed`, `failed`)
- `uploaded_by` (optional)
- `uploaded_at`
- `processed_at`
- `processing_error` (nullable)

### 4.2 BIM Structure & Elements

#### `elements`
Canonical representation of IFC products/elements.

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK -> model_versions)
- `global_id` (IFC GlobalId, indexed)
- `ifc_entity_type` (e.g., IfcWall)
- `name`
- `object_type`
- `category` (normalized category)
- `type_id` (FK -> element_types, nullable)
- `level_id` (FK -> levels, nullable)
- `space_id` (FK -> spaces, nullable)
- `is_external` (nullable boolean)
- `attributes` (JSONB, selected raw attributes)
- `created_at`

#### `element_types`
Type definitions reused by elements.

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK)
- `global_id`
- `ifc_entity_type`
- `name`
- `category`
- `attributes` (JSONB)

#### `levels`
Storey/level information.

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK)
- `global_id`
- `name`
- `elevation`
- `elevation_unit`

#### `spaces`
Spatial rooms/spaces.

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK)
- `global_id`
- `name`
- `long_name`
- `level_id` (FK -> levels, nullable)

### 4.3 Properties, Quantities, Materials, Classifications

#### `properties`
Normalized property values (EAV-style with provenance).

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK)
- `element_id` (FK -> elements, nullable for type/project properties)
- `element_type_id` (FK -> element_types, nullable)
- `pset_name`
- `property_name`
- `value_text` (nullable)
- `value_number` (nullable)
- `value_boolean` (nullable)
- `value_json` (JSONB, nullable)
- `data_type`
- `unit` (nullable)
- `source_path` (e.g., `Pset_WallCommon.FireRating`)
- `extracted_at`

> Implementation note: keep one typed value column strategy clear (or a controlled union) to simplify querying.

#### `quantities`
Measured or extracted quantities.

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK)
- `element_id` (FK -> elements)
- `qset_name` (nullable)
- `quantity_name` (e.g., NetVolume, GrossSideArea, Length)
- `quantity_kind` (`area`, `volume`, `length`, `count`, `weight`, `other`)
- `value`
- `unit`
- `source_type` (`ifc_quantity`, `ifc_property`, `derived`)
- `formula_or_method` (nullable)
- `is_estimated` (boolean)
- `extracted_at`

#### `materials`
Material definitions.

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK)
- `global_id` (nullable)
- `name`
- `category` (nullable)

#### `element_materials`
Element-to-material association.

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK)
- `element_id` (FK -> elements)
- `material_id` (FK -> materials)
- `association_type` (e.g., layer, constituent, profile, single)
- `thickness` (nullable)
- `thickness_unit` (nullable)
- `fraction` (nullable)

#### `classifications`
Classification references (e.g., Uniclass, Omniclass).

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK)
- `element_id` (FK -> elements)
- `system_name`
- `code`
- `description` (nullable)

### 4.4 Relationships & Quality

#### `relationships`
Stores meaningful relationships among entities.

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK)
- `source_element_id` (FK -> elements, nullable)
- `target_element_id` (FK -> elements, nullable)
- `relationship_type` (e.g., `ContainedInStorey`, `FillsVoid`, `VoidsElement`, `Connects`)
- `source_global_id` (nullable)
- `target_global_id` (nullable)
- `metadata` (JSONB)

#### `quality_findings`
Validation and quality issues.

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK)
- `element_id` (FK -> elements, nullable)
- `rule_id` / `check_code`
- `severity` (`info`, `warning`, `error`)
- `category` (`missing_data`, `classification`, `consistency`, `schema`, `ids`, etc.)
- `message`
- `details` (JSONB)
- `status` (`open`, `acknowledged`, `resolved`, `ignored`)
- `detected_at`

### 4.5 Cost & Schedule (Later Phases)

#### `cost_items`
Cost line items linked to quantities/elements.

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK)
- `element_id` (FK -> elements, nullable)
- `code`
- `description`
- `quantity`
- `unit`
- `unit_cost`
- `currency`
- `total_cost`
- `price_source`
- `price_date`

#### `activities`
Schedule activities for 4D/progress workflows.

Suggested fields:
- `id` (UUID, PK)
- `project_id` (FK)
- `name`
- `planned_start`
- `planned_end`
- `actual_start` (nullable)
- `actual_end` (nullable)
- `status`

#### `element_activities`
Mapping between elements and activities.

Suggested fields:
- `id` (UUID, PK)
- `model_version_id` (FK)
- `element_id` (FK)
- `activity_id` (FK)
- `planned_percent` (nullable)
- `actual_percent` (nullable)

## 5. Minimum MVP Tables

For the MVP, prioritize:

- `projects`
- `models`
- `model_versions`
- `elements`
- `element_types`
- `properties`
- `quantities`
- `materials` / `element_materials`
- `levels` / `spaces` (at least basic spatial context)
- `relationships` (basic containment)
- `quality_findings`

Defer `cost_items`, `activities`, and `element_activities` until later phases.

## 6. Identity, Versioning, and Comparison

### Element Identity

- Store IFC `GlobalId` in `elements.global_id`.
- `GlobalId` is the primary key for cross-version element matching.
- Internal UUIDs remain the database primary keys.

### Versioning Rules

- A new upload creates a new `model_versions` row.
- Extracted records are linked to that `model_version_id`.
- Do not overwrite previous version data.
- Comparison is performed between two `model_version_id` values.

### Revision Comparison Output (Concept)

For each compared element (`GlobalId`):

- `added` — exists in new version only
- `removed` — exists in old version only
- `changed` — exists in both but key properties/quantities/type/location changed
- `unchanged` — no relevant differences

Comparison should be able to report:

- new elements count
- deleted elements count
- changed elements count
- changed properties/quantities by category

Implementation rules (`CompareModelVersionsUseCase`, all `changed_fields` values unique and deterministically ordered):

- Matching is strictly by `GlobalId`; changing an element's `GlobalId` yields one `removed` and one `added` entry (no fuzzy re-key matching).
- Both versions must exist and have status `processed` (otherwise `EntityNotFoundError` / `DomainValidationError`).
- Scalar fields compared: `ifc_entity_type`, `type_name`, `object_type`, `level_name`, `name`.
- Materials are compared as ordered `material_names` lists (layer order preserved from IFC); reported as `material_names`.
- Properties are keyed by `(pset_name, name)` so identically named properties in different property sets never collide; both `value` (floats rounded to 6 decimals) and `unit` changes, additions, and removals (including `None` values) are detected. Reported as `property:{pset_name}.{prop_name}` (or `property:{prop_name}` when `pset_name` is empty). `is_external` is derived from the `IsExternal` property and is therefore reported via its property label.
- Quantities are keyed by `(qset_name, name)` and matched to elements by `element_global_id`; value (6-decimal tolerance), `unit`, `kind` changes and quantity additions/removals are detected. Reported as `quantity:{qset_name}.{quantity_name}`.
- Renaming a storey changes `level_name` for every element assigned to it, so those elements are reported as `changed` with `level_name` (value-based diff behavior; spatial coordinate placement changes within the same storey are not stored in canonical elements and are not diffed).

## 7. Provenance & Units

Every measurable or reportable value should retain provenance.

Required provenance fields (where applicable):

- `model_version_id`
- source entity (`element_id` / `global_id`)
- `source_type` or `source_path`
- `unit`
- extraction/derivation method
- timestamp

### Unit Normalization

- Detect source units from IFC/model context.
- Store normalized units consistently (e.g., m, m2, m3, mm as defined by convention).
- Preserve original unit when needed for auditability.

## 8. Indexing & Performance (Initial)

Recommended indexes:

- `model_versions(model_id, uploaded_at DESC)`
- `model_versions(idempotency_key)` unique
- `elements(model_version_id, ifc_entity_type)`
- `elements(model_version_id, global_id)` unique
- `elements(model_version_id, level_id)`
- `properties(model_version_id, element_id)`
- `properties(model_version_id, pset_name, property_name)`
- `quantities(model_version_id, element_id)`
- `quantities(model_version_id, quantity_kind)`
- `quality_findings(model_version_id, severity, status)`

For JSONB-heavy use cases, add GIN indexes only when query patterns justify them.

## 9. Data Quality Constraints

- `global_id` required for element-level records when present in IFC.
- `model_version_id` required for all extracted records.
- Quantities must include `unit` and `source_type`.
- Quality findings must include `rule_id/check_code` and `severity`.
- Enum-like fields (`status`, `severity`, `quantity_kind`) should be constrained.
- Use foreign keys for core relationships.

## 10. Example: Traceable Quantity Record

```json
{
  "model_version_id": "9f...",
  "element_global_id": "3kT$1...",
  "ifc_entity_type": "IfcWall",
  "quantity_name": "NetSideArea",
  "quantity_kind": "area",
  "value": 24.8,
  "unit": "m2",
  "source_type": "ifc_quantity",
  "qset_name": "Qto_WallBaseQuantities",
  "is_estimated": false
}
```

This record can be audited, compared across versions, and used safely in QTO reports.
