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
- `file_hash` (SHA-256 hex, 64 chars)
- `idempotency_key` (trimmed, non-empty, max 255 chars; **unique per `model_id`**)
- `status` (`queued`, `processing`, `processed`, `failed`)
- `uploaded_by` (optional — not implemented in current schema)
- `uploaded_at`
- `processed_at`
- `processing_error` (nullable, max 2000 chars stored)
- `processing_warnings` (JSON list of strings — extraction warnings from `ExtractedModelData.warnings`, defaults to `[]`)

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

#### Implemented Physical Schema Mapping (Current MVP)

The physical schema currently implements **6 tables** (`projects`, `models`, `model_versions`, `elements`, `quantities`, `quality_findings`) via SQLAlchemy ORM (`reka_core.infrastructure.persistence.orm`) and Alembic (`b82ecf339125` + `c4d8e2f10a91`). Flexible JSON is stored in SQLAlchemy `JSON` columns (PostgreSQL `json`, SQLite serialized JSON), not `JSONB`.

| Logical concept (§4) | Physical implementation | Intentional simplification / known limitation |
|---|---|---|
| `projects` | `projects` (`id`, `name` ≤200, `code` ≤64 unique nullable, `description`, `created_at`, `updated_at`) | `code` is **case-sensitive** exact match, trimmed (whitespace-only becomes `NULL`); same rule in SQLite, PostgreSQL, and `InMemory`. |
| `models` | `models` (`id`, `project_id` FK, `name` ≤200, `source_model_identifier` ≤255, `discipline` ≤100, `created_at`) | `source_system` is represented by `source_model_identifier` (trimmed, required); unique per `(project_id, source_model_identifier)` (`uq_model_identifier_per_project`). |
| `model_versions` | `model_versions` (all fields in §4.1 except `uploaded_by`, plus `file_uri`, `file_size_bytes`, `progress`) | `file_uri` stores local filesystem path (or storage URI); `processing_warnings` stores `ExtractedModelData.warnings`. |
| `elements` | `elements` (`id` UUID PK, `model_version_id` FK, `global_id` ≤64, `ifc_entity_type`, `category`, `name` ≤512, `object_type`, `type_name`, `level_name`, `is_external`, `properties` JSON, `material_names` JSON) | `type_name` (from `IfcRelDefinesByType` type entity) and `object_type` (raw `ObjectType` attribute) are separate columns; unique `(model_version_id, global_id)` (`uq_element_global_id_version`). `level_id`, `type_id`, `space_id` FKs are not populated. |
| `element_types` | Denormalized into `elements.type_name` (string name only) | No separate type table, type attributes JSON, or type GlobalId stored. |
| `levels` / `spaces` | Denormalized into `elements.level_name` | Storey resolved via `ifcopenshell.util.element.get_container(product, ifc_class="IfcBuildingStorey")` (climbs out of `IfcSpace` to owning storey). Elevation, storey GlobalId, and space membership are not persisted; `Element.level_id` remains `None`. |
| `properties` | Embedded JSON array in `elements.properties` | Each entry holds `{pset_name, name, value, data_type, unit, source_path}` where `source_path = "{pset_name}.{name}"`; parent `elements.id` + `model_version_id` provide `element_id` and version provenance; `processed_at` on `model_versions` is extraction timestamp. Type psets come from `IfcTypeObject.HasPropertySets` merged per-property with occurrence `IfcRelDefinesByProperties` (occurrence wins per property, matching `get_psets(..., should_inherit=True)`). |
| `quantities` | `quantities` relational table | `name` column holds `quantity_name`; `element_id` (UUID of `Element` within that version) + `element_global_id` + `model_version_id` link each quantity to its element; `qset_name`, `source_type` (`ifc_quantity`), `is_estimated` (`False`) persisted. `formula_or_method` not implemented. |
| `materials` / `element_materials` | Denormalized into `elements.material_names` (ordered list of names) | Recursive extraction resolves `IfcMaterial`, `IfcMaterialLayerSetUsage` -> `ForLayerSet` -> `MaterialLayers`, `IfcMaterialList`, `IfcMaterialConstituentSet` (`MaterialConstituents`, IFC4), `IfcMaterialProfileSetUsage` -> `ForProfileSet` -> `IfcMaterialProfileSet` (`MaterialProfiles`, IFC4). Material layer thickness, fraction, and association type are **not** stored (names only). |
| `quality_findings` | `quality_findings` (`id`, `model_version_id`, `element_id`, `element_global_id`, `rule_id`, `severity`, `category`, `message`, `status`, `details` JSON, `detected_at`) | Replaced per version on quality run (`replace_for_version`); `status` defaults to `open`. |
| `relationships`, `classifications`, `spaces` | Not persisted | Spatial containment is used transiently during parsing to derive `level_name`. |

## 6. Identity, Versioning, and Comparison

### Element Identity

- Store IFC `GlobalId` in `elements.global_id`.
- `GlobalId` is the primary key for cross-version element matching.
- Internal UUIDs remain the database primary keys.
- **GlobalId integrity (enforced in `ProcessModelVersionUseCase` and parser):**
  - `global_id` is always the real IFC `IfcRoot.GlobalId` (trimmed). The parser never fabricates fallback IDs (`ifc-<step_id>` was removed).
  - Missing/blank `GlobalId` on any extracted element, or duplicate `GlobalId` values within a single model version, fail processing with `DomainValidationError` and record a descriptive `processing_error` on the version (`status = failed`). `ModelVersion` is marked `failed` in a fresh transaction even though the parse transaction is rolled back, so no partial element rows are left behind.
  - Database uniqueness is also enforced by `uq_element_global_id_version` on `(model_version_id, global_id)` (and by `DomainConflictError` in `InMemory` for parity).

### Versioning Rules

- A new upload creates a new `model_versions` row (unless it is an idempotent replay — see below).
- Extracted records are linked to that `model_version_id`.
- Do not overwrite previous version data. Reprocessing an existing `FAILED` version replaces its `elements`, `quantities`, and `quality_findings` atomically per version via `replace_for_version`.
- Comparison is performed between two `model_version_id` values.

#### Idempotency, Uniqueness, and Concurrency Contract

- **Normalization before lookup and persistence** (`UploadIfcModelUseCase`): `source_model_identifier`, `idempotency_key`, `source_application`, `version_label`, and `Model.name` are stripped of surrounding whitespace; blank `idempotency_key` / `source_model_identifier` / `source_application` are rejected with `DomainValidationError` (HTTP 422). `file_name` is sanitized to a safe basename (path components, control characters, and Windows-reserved characters removed; max 512 chars preserving `.ifc` suffix) and also validated to end with `.ifc`.
- **Idempotency scope:** `idempotency_key` is unique **per model**, enforced by `uq_model_version_idempotency_key` on `(model_id, idempotency_key)` (plus a non-unique index `ix_model_versions_idempotency_key`). Different projects or different models may reuse the same key without collision or cross-project data leakage.
- **Idempotent replay (same model + same key + same SHA-256 `file_hash`):** returns the existing `ModelVersion` with no new `model_versions` row, no new file written to storage, and no duplicate job enqueued.
- **Key reused with different bytes (same model + same key + different `file_hash`):** raises `DomainConflictError` -> HTTP **409 Conflict**, instructing the caller to use a new `idempotency_key`. It never silently returns an older file's version.
- **Race handling:** if two concurrent uploads race to create the same model or the same `(model_id, idempotency_key)` version, database unique constraints serialize them. `SqlAlchemyUnitOfWork` and its repositories catch `sqlalchemy.exc.IntegrityError` on `flush()`/`commit()`, roll back the session, and raise domain `DomainConflictError` (never leaking raw SQL errors or HTTP 500 for expected uniqueness conflicts). `UploadIfcModelUseCase` catches `DomainConflictError`, re-reads in a fresh transaction, and returns the winner's version if it matches `file_hash` (up to 3 attempts). `CreateProjectUseCase` converts duplicate `Project.code` conflicts to `DomainValidationError` (HTTP 422). `seed_demo_project` tolerates concurrent multi-replica startup seeding via `DomainConflictError` -> re-read existing project.
- **Enqueue failure after DB commit:** if job queue submission raises after the `queued` version row is committed, the version is marked `failed` with `processing_error` beginning `"Failed to enqueue processing job:"` and the error is propagated to the caller — a failed enqueue never leaves an unannounced orphaned `queued` row (stale `queued`/`processing` sweep and worker recovery are covered in Step 6).
- **SQLite vs PostgreSQL length parity:** string length limits matching ORM `String(n)` (`Project.code` 64, `Model.name` 200, `source_model_identifier` 255, `discipline` 100, `ModelVersion.version_label` 200, `source_application` 120, `file_name` 512, `idempotency_key` 255, `ifc_schema` 64, `export_configuration` 255) are enforced in domain `__post_init__` / upload validation so SQLite (which ignores `VARCHAR(n)` limits) and PostgreSQL accept/reject the same inputs.
- **`InMemoryUnitOfWork` scope:** `InMemory` repositories enforce the same uniqueness rules and raise `DomainConflictError` for test parity with SQL, but `InMemoryUnitOfWork` deep-copies store snapshots per context and is intended for single-threaded tests — not concurrent production workloads.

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
- Quantities are keyed by `(qset_name, name)` and matched to elements by `element_global_id`; value (6-decimal tolerance), `unit`, `kind` changes and quantity additions/removals are detected. Reported as `quantity:{qset_name}.{quantity_name}` (or `quantity:{quantity_name}` when `qset_name` is empty).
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

- Detect source units from IFC/model context (`IfcProject.UnitsInContext.Units` indexed once per file; conversion scale via `ifcopenshell.util.unit.get_unit_scale`).
- **Two explicit unit conventions (do not mix them):**
  1. **Quantities (`Quantity` / `quantities` table) — scaled to canonical SI:**
     - `IfcQuantityArea` -> `m2`, `IfcQuantityVolume` -> `m3`, `IfcQuantityLength` -> `m`, `IfcQuantityCount` -> `count`, `IfcQuantityWeight` -> `kg` (project mass unit scale × 0.001 because IFC `MASSUNIT` is gram-relative and weight quantities are gram-relative).
     - Project scale from `IfcUnitAssignment` is multiplied by `q.Unit` override scale (`ifcopenshell.util.unit.get_unit_scale(q.Unit)`, or gram-relative for weight) when a quantity carries an explicit unit override; `IfcQuantityCount` is never scaled by physical units.
     - Values are rounded to 6 decimals (`round(scaled, 6)`), with `unit` set to the canonical symbol and `is_estimated = False`, `source_type = ifc_quantity`.
     - Non-`IfcPhysicalSimpleQuantity` entries, unrecognized physical quantity classes (`kind == other`, e.g. `IfcQuantityTime`), non-numeric values, and **negative values** are skipped. Negative skips emit a summary entry in `ExtractedModelData.warnings`, which `ProcessModelVersionUseCase` persists in `ModelVersion.processing_warnings` (and logs server-side) so the version is `processed` **with visible provenance warnings** rather than silent data loss.
  2. **Properties (`PropertyValue` in `elements.properties`) — raw value + symbolic source unit:**
     - `value` is the **raw stored IFC `NominalValue`** primitive (`str`, `int`, `float`, `bool`, or `None`); it is **NOT** scaled to SI. A length of `200` from a millimeter project is stored as `value = 200, unit = "mm"`.
     - `unit` is the symbolic unit label (`ifc_unit.get_unit_symbol`) resolved from `IfcPropertySingleValue.Unit` if explicitly set, otherwise from the project unit whose `UnitType` matches `ifc_unit.get_measure_unit_type(NominalValue)` (e.g., `IfcLengthMeasure` -> project `LENGTHUNIT`). When no matching project unit exists (typical for boolean, label, and identifier properties in IFC2X3) `unit` is `None`.
     - **Cross-model rule:** callers comparing or aggregating `PropertyValue.value` across models must convert with `convert_to_canonical(value, unit, target_unit)` (`reka_core.domain.quantities.units`), never assume `PropertyValue.value` is SI. `convert_to_canonical` normalizes unit aliases (`²`/`³`, `sqm`, `sqft`, `meter`, `no`/`pcs`, etc.) and raises `ValueError` on unknown units **and on incompatible physical dimensions** (length ↔ area/volume/mass/count). Supported base dimensions: length (`m`, `cm`, `mm`, `in`, `ft`), area (`m2`, `cm2`, `mm2`, `ft2`), volume (`m3`, `l`), count (`count`), mass (`kg`, `g`). Domain `convert_to_canonical` is a pure helper; canonical quantities stored by the parser are already in SI and do not require post-conversion.
- **Property `data_type` limitation:** `PropertyValue.data_type` is the Python primitive type name (`str`, `int`, `float`, `bool`) produced by `_to_primitive`; the specific IFC measure class (e.g., `IfcLengthMeasure` vs `IfcLabel`) is not persisted in `PropertyValue` (future additive field if required, leaving `data_type` compatible).
- **Property lookup by bare name:** domain helpers `Element.property_value(name)` and `Element.missing_required_properties(...)` (used by quality rules and `IsExternal` lookup) match `PropertyValue.name` case-insensitively and return the **first** matching entry in pset iteration order regardless of `pset_name`. Two different property sets containing the same property name can therefore shadow each other in rule checks. Revision diffing (`CompareModelVersionsUseCase`) does **not** use this helper — it keys strictly by `(pset_name, name)`.
- **Exposed provenance in API:** `ModelVersionResponse` includes `file_hash` and `processing_warnings`; `ElementResponse` includes `type_name`, `object_type`, `level_name`, `material_names`, and `properties` (with `unit` and `source_path`); `QuantityResponse` includes `element_id`, `element_global_id`, `qset_name`, `source_type`, `unit`, and `is_estimated`. Revision comparison responses link back to `base_version_id` and `target_version_id`.

## 8. Indexing & Performance (Initial)

Recommended indexes:

- `model_versions(model_id, uploaded_at DESC)`
- `model_versions(idempotency_key)` non-unique index (for cross-model diagnostics/lookups)
- `model_versions(model_id, idempotency_key)` unique (`uq_model_version_idempotency_key`)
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
