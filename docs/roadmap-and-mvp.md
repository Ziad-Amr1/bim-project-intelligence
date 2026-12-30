# Roadmap & MVP

## 1. Delivery Strategy

Build BIM Project Intelligence incrementally. Prove the ingestion and data engine first, then build analytics and user-facing workflows on top of it.

Guiding principles:

- Data correctness before UI polish.
- MVP before full platform.
- Versioning and data quality from the foundation.
- Open standards before proprietary formats.
- AI features only after the data engine is trustworthy.

## 2. Delivery Phases

### Phase 01 — IFC Intelligence Engine

**Priority: 1 — Foundation**

Goal: read real IFC models reliably and understand their content in a structured way.

Capabilities:

- Upload IFC
- IFC schema detection
- Element extraction
- Property sets extraction
- Materials and relationships extraction
- Spatial hierarchy extraction
- Unit normalization
- IFC validation

Deliverable:

A working backend/worker pipeline that ingests IFC files and stores normalized canonical data with traceability and processing status.

Exit Criteria:

- Processes real Revit-exported IFC files without crashes.
- Detects schema version correctly.
- Stores elements, properties, levels, basic relationships, and materials.
- Marks failed jobs clearly with diagnosable errors.

---

### Phase 02 — BIM Data Dashboard

**Priority: 2 — Usability and exploration**

Goal: allow users to explore model data and act on insights.

Capabilities:

- Project overview
- Elements by category
- Elements by level
- Materials analysis
- Missing properties analysis
- Model completeness indicators
- Interactive tables and filters

Deliverable:

A web dashboard and model explorer backed by real stored data.

Exit Criteria:

- Users can filter elements by category, level, and type.
- Dashboards reflect live database aggregates for a selected model version.
- Missing-data views show concrete element-level examples.

---

### Phase 03 — Quantity Takeoff Engine

**Priority: 3 — Quantity workflows**

Goal: produce reviewable, exportable quantity tables.

Capabilities:

- Wall area calculation
- Slab area and volume
- Concrete quantities
- Door and window counts
- Material quantities
- Quantity reports and exports

Deliverable:

A QTO module with provenance, unit handling, and export.

Exit Criteria:

- Extracted QTO values carry units and sources.
- Aggregates by category/level are reproducible.
- Results can be compared against Revit schedules on fixture models.

---

### Phase 04 — BIM Quality & Compliance

**Priority: 4 — Quality automation**

Goal: measure and enforce model information quality.

Capabilities:

- Missing information detection
- Required property checks
- Classification checks
- Model consistency checks
- Automated quality reports
- IDS validation

Deliverable:

A rule/IDS-based validation module with quality reports and findings management.

Exit Criteria:

- Users can run quality checks on a model version.
- Findings include severity, rule reference, and affected element.
- IDS checks can produce machine-readable and human-readable reports (direction: JSON/HTML/BCF via IfcTester where supported).

---

### Phase 05 — Cost & Project Intelligence

**Priority: 5 — Commercial insight**

Goal: connect quantities to cost data with traceable price assumptions.

Capabilities:

- BOQ generation
- Unit cost database
- Material cost estimation
- Budget analysis
- Cost changes between versions

Deliverable:

A costing module with versioned price lists and cost variance reporting.

Exit Criteria:

- Cost estimates clearly state price source, currency, and price date.
- Cost changes can be compared between model versions.

---

### Phase 06 — 4D & Sustainability

**Priority: 6 — Advanced project intelligence**

Goal: extend the platform into schedule-linked progress and sustainability analytics.

Capabilities:

- Activity-to-element mapping
- Planned vs actual progress
- Schedule visualization
- Material carbon factors
- Embodied carbon metrics
- Sustainability reports

Deliverable:

4D and carbon/sustainability analytics built on canonical element and quantity data.

Exit Criteria:

- Progress metrics use explicit schedule and site update sources.
- Carbon calculations document emission factors, sources, and system boundaries.

## 3. Open Standards Strategy

Use open standards instead of inventing proprietary equivalents.

| Standard | Role in BIM Project Intelligence |
|---|---|
| IFC | Model data exchange |
| IDS | Information delivery specification and automated requirement validation |
| BCF | Issue/finding exchange with BIM tools |
| OpenAPI | Documented API contracts and integration contracts |

### Notes on Standards Adoption

- IDS is a buildingSMART standard (published as official in June 2024) for defining and validating information requirements.
- IfcOpenShell provides `IfcTester` for IDS validation, enabling checks and report generation (including JSON, HTML, and BCF workflows).
- BCF can later be used to return findings from BIM Project Intelligence to RevitAI Studio or other tools.

## 4. MVP Definition

### MVP Name

**BIM Intelligence — MVP**

### Scope (5 Core Features Only)

1. **IFC Upload & Processing**
   - Upload an IFC file.
   - Show file type, IFC schema/version, and processing status.

2. **Model Explorer**
   - Browse elements by Category, Level, Type, and Properties.

3. **BIM Dashboard**
   - Display element statistics, area summaries, material summaries, and missing property indicators.

4. **Quantity Takeoff**
   - Extract core quantities with units and source of each value.

5. **Model Quality Report**
   - Validate information requirements and generate a quality issues report.

### Explicitly Deferred from MVP

- Cost estimation UI and unit price databases
- 4D scheduling and site progress tracking
- Sustainability/carbon dashboards
- Advanced AI recommendations
- Complex multi-product orchestration

## 5. MVP Architecture Scope

Must run locally via Docker Compose:

- Next.js web app
- FastAPI backend
- Background worker
- PostgreSQL
- Redis
- MinIO (or S3-compatible storage)

Core backend flow:

1. Upload IFC.
2. Save to object storage.
3. Create `ModelVersion` and enqueue processing.
4. Worker extracts with IfcOpenShell.
5. Save normalized records to PostgreSQL.
6. Serve dashboard, explorer, QTO, and quality results via API.

## 6. MVP Acceptance Criteria

### Functional Acceptance

- **AC-01:** A user can upload a valid IFC file exported from Revit.
- **AC-02:** The system detects and displays the IFC schema (e.g., IFC4, IFC2X3).
- **AC-03:** Processing status transitions correctly (`queued` -> `processing` -> `processed` or `failed`).
- **AC-04:** Extracted elements appear in the Model Explorer with category, type, and level where available.
- **AC-05:** Users can filter elements by category, level, and type.
- **AC-06:** The BIM Dashboard displays counts by category, area/volume summaries where available, and missing property metrics.
- **AC-07:** Quantity Takeoff lists core quantities with units and provenance.
- **AC-08:** Model Quality Report lists missing or invalid required information with affected elements.
- **AC-09:** Re-uploading a new IFC version creates a new model version without overwriting the previous one.
- **AC-10:** The system detects differences between two versions (added, removed, and changed elements).

### MVP Success Criterion (Primary)

> Upload a real IFC file exported from Revit, process and store its data, display results in the web UI, then upload a new version and detect the differences between versions.

## 7. Data Acceptance Tests & Verification

Automated testing is mandatory and should use a diverse set of IFC test fixtures.

### Fixture Strategy

- Minimal synthetic IFC files (simple wall, door, slab)
- Real-world Revit-exported IFC files from multiple disciplines
- Multiple IFC schema versions (start with what Revit exports reliably)
- Files with missing properties and units
- Two related model versions with known differences

### Reference Validation

Compare extraction results against known reference outputs, especially **Revit schedules**.

Validate:

- element counts by category/type/level
- wall/slab area and volume
- door/window counts
- quantity units
- spatial containment relationships
- `GlobalId` identity across versions

### Test Levels

- **Unit tests:** parsers, normalizers, unit converters, quantity mappers
- **Integration tests:** upload -> queue -> worker -> DB -> API
- **Regression tests:** fixture extraction vs expected snapshot values
- **Comparison tests:** revision diff accuracy on controlled model changes

## 8. Domain Realities & Boundaries

Two areas require honest scope definitions:

### 1) Progress Tracking (4D)

An IFC file alone does **not** tell you actual construction progress on site.

Progress tracking requires:

- a project schedule
- construction updates / progress records
- or verified site evidence (e.g., reports, inspections, linked data)

Therefore, 4D and progress analytics are Phase 06, not MVP.

### 2) Cost & Sustainability

Quantities alone are insufficient for cost or carbon decisions.

Cost estimation requires:

- local, dated unit price libraries
- currency handling
- pricing assumptions

Sustainability requires:

- trusted carbon/emission factors
- documented calculation boundaries
- clear lifecycle stage assumptions

Both must explicitly display data sources and dates when implemented.

## 9. Technical Notes on IFC Compatibility

- IFC is the recommended primary exchange standard (buildingSMART maintains IFC 4.3.2.0, also published as ISO 16739-1:2024).
- Do **not** hard-require IFC 4.3 in the first release.
- Test the IFC schemas exported by Revit directly with IfcOpenShell.
- Verify geometry processing compatibility and quantity availability before depending on them.
- Prefer reliable IFC quantity sets and property data where geometry processing is unreliable or slow.

## 10. Hiring & Portfolio Positioning

This project demonstrates cross-disciplinary capability rather than a single framework.

| Target Role | What the Project Proves |
|---|---|
| BIM Developer | IFC, Revit integration, model data semantics |
| BIM Data Engineer | Ingestion, ETL, canonical data modeling |
| Data Engineer | Pipelines, PostgreSQL, background processing, data quality |
| Backend Developer | FastAPI, workers, validation, contracts |
| Full-stack Developer | Next.js, React, dashboards, data visualization |
| BIM Analyst | QTO, model quality, project analytics |

It can also serve as a foundation for specialized roles in Digital Construction and BIM Automation.

## 11. Immediate Next Steps (Before Writing Code)

1. Confirm repository name and initial ownership structure.
2. Draft the full PRD and Architecture document.
3. Define MVP database schema and migrations plan.
4. Define OpenAPI contracts for upload, status, elements, QTO, quality, and comparison endpoints.
5. Prepare 3–5 real IFC fixtures (including a version pair for comparison testing).
6. Record known Revit schedules for those fixtures as acceptance benchmarks.
7. Scaffold the repository and Docker Compose environment.
