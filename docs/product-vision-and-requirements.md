# Product Vision & Requirements

## 1. Executive Summary

**BIM Project Intelligence** is a proposed platform that transforms BIM models into structured project data for analytics, quality control, quantity takeoff, cost insight, and project performance tracking.

The project is not intended to be a simple dashboard that displays basic counts such as walls or doors. Its core value is a complete **BIM Data Pipeline** that ingests model data, validates and normalizes it, stores it in a canonical model, and exposes it for reporting and decision-making.

This makes the project a strong portfolio and product foundation because it combines:

- BIM domain knowledge
- Software engineering
- Data engineering
- Architecture and system design
- Practical workflows used by design, consulting, and project management teams

## 2. Problem Statement

BIM models contain rich project information, but that information is often difficult to:

- extract consistently across model versions
- query for analytics and reporting
- validate for completeness and quality
- connect to quantities, cost, and schedule workflows
- share across tools without tight vendor lock-in

Teams frequently rely on manual exports, fragmented spreadsheets, or tool-specific workflows. This creates slow reporting, inconsistent quantities, poor traceability, and limited visibility into model quality and change.

## 3. Product Vision

Build a **BIM Data & Project Intelligence platform** that converts BIM models into trusted, versioned, and analyzable project data.

### Vision Statement

Enable AEC teams to upload or receive BIM models, process them through a reliable IFC-based pipeline, and use the resulting data for dashboards, QTO, quality audits, cost analysis, and project control.

## 4. Product Goals

1. **Reliable BIM ingestion** — parse and validate IFC-based model data safely and repeatably.
2. **Canonical data model** — normalize BIM data into a structured schema that supports querying and analytics.
3. **Actionable analytics** — provide dashboards and reports that support real project decisions.
4. **Traceable outputs** — preserve source, units, model version, and element identity for every important value.
5. **Quality-first workflows** — detect missing or inconsistent information early.
6. **Integration-ready design** — integrate with RevitAI Studio and other systems through open standards and APIs.
7. **Scalable foundation** — support future cost, 4D, sustainability, and AI-assisted analysis without redesigning the core.

## 5. Non-Goals (Initial Stages)

- Building a Revit-only analytics platform.
- Replacing Revit authoring workflows.
- Starting with AI features before the data engine is reliable.
- Building microservices from day one.
- Supporting every advanced BIM use case in the MVP.
- Treating raw IFC files as the only data store.

## 6. Target Users & Stakeholders

| User / Stakeholder | Primary Needs |
|---|---|
| BIM Engineer / BIM Coordinator | Model exploration, property checks, quality findings, revision comparison |
| BIM Manager | Model quality, completeness, compliance, and team-level visibility |
| Quantity Surveyor / Cost Engineer | Reliable quantities, traceable measurements, exportable QTO data |
| Project Manager / Project Controls | Project overview, progress indicators, change visibility, decision support |
| Software / Digital Construction Team | API access, predictable contracts, extensible data model |
| RevitAI Studio (system) | Automated model submission, finding exchange, downstream analysis |

## 7. Product Scope

### In Scope

- IFC upload and processing
- IFC schema detection and validation
- Element, property, quantity, material, and relationship extraction
- Spatial hierarchy extraction (project/site/building/storey/space context)
- Unit normalization
- Canonical storage in PostgreSQL
- Model versioning and revision comparison
- Dashboards and interactive model exploration
- Quantity takeoff and basic reporting
- Model quality/compliance checks (including IDS-based validation direction)
- API-based integration with RevitAI Studio

### Out of Scope for MVP

- Full 4D construction progress platform
- Full cost estimation with regional price management UI
- Full sustainability/carbon reporting
- Real-time site progress ingestion
- Advanced AI recommendations
- Multi-tenant enterprise administration

## 8. Relationship to RevitAI Studio

The recommended approach is to treat RevitAI Studio and BIM Project Intelligence as two independent products under one ecosystem.

### RevitAI Studio — Authoring & Automation

Primary responsibility: work inside/around the model authoring workflow.

- Create and modify elements
- Furniture layout
- Stairs and documentation automation
- Model validation inside authoring context
- Execute commands in Revit
- Assist engineers with design decisions

### BIM Project Intelligence — Data & Analytics

Primary responsibility: understand model data and convert it into project intelligence.

- IFC data extraction
- Model database
- Quantity takeoff
- Cost analysis
- Model quality analytics
- Model revision comparison
- Construction progress analytics

### Integration Principle

Each product must be able to operate independently. Integration should happen through an **Integration Layer** with versioned data contracts.

Recommended integration mechanisms:

- IFC
- REST APIs
- Versioned data contracts
- BCF (for issue/finding exchange)

No shared database. No direct internal code dependency.

## 9. End-to-End Integration Scenario

1. An engineer opens a project in Revit.
2. RevitAI Studio performs an audit and fixes selected issues.
3. RevitAI Studio exports an IFC version of the model.
4. BIM Project Intelligence receives the IFC and runs extraction.
5. The platform analyzes elements, quantities, and properties.
6. A dashboard displays quantities, missing data, and model quality indicators.
7. If issues are found, the platform records findings and can later return them to RevitAI Studio for action.

This creates two specialized systems that work together as one ecosystem.

## 10. Key Product Requirements

### 10.1 Ingestion & Processing

- Accept IFC files from upload and API submission.
- Detect IFC schema/version.
- Parse elements, property sets, quantities, materials, relationships, and spatial structure.
- Validate file structure and required data.
- Normalize units and data types.
- Process large files asynchronously.

### 10.2 Data Management

- Store original IFC files in object storage.
- Store structured extracted data in PostgreSQL.
- Preserve `GlobalId` for element identity across versions.
- Track model versions and processing status.
- Record source, unit, and model version for extracted values.

### 10.3 Analytics & Exploration

- Project overview dashboard.
- Element counts by category, type, and level.
- Material and property completeness analysis.
- Interactive filtering and tabular exploration.
- Exportable reports.

### 10.4 Quantity Takeoff

- Calculate basic quantities (area, volume, length, count) where available.
- Support common categories (walls, slabs, doors, windows, concrete elements).
- Show quantity provenance (source property/quantity set, unit, version).

### 10.5 Quality & Compliance

- Detect missing required properties/information.
- Run consistency and completeness checks.
- Support IDS-based validation direction.
- Produce quality reports with actionable findings.

### 10.6 Versioning & Change

- Compare two model versions.
- Identify added, removed, and changed elements.
- Highlight property and quantity changes.

## 11. Strategic Decisions

1. **Separate repository** for BIM Project Intelligence.
2. **IFC-first** exchange strategy to support models from multiple authoring tools.
3. **Do not impose IFC 4.3 only** for the first release; validate actual Revit export compatibility with IfcOpenShell, especially geometry processing.
4. **No AI features first**; build a correct and testable data engine first.
5. **Model versioning and data quality are foundational**.
6. **Modular monolith + worker** for the initial architecture.

## 12. Success Criteria

The project will be considered successful at the MVP stage when it can:

- accept a real IFC file exported from Revit
- process and validate the file
- extract and store structured BIM data
- display dashboard and model exploration results
- generate basic quantity and quality outputs
- accept a new model version and show differences against a previous version
- produce results that can be verified against known reference outputs (e.g., Revit schedules)

## 13. References

- buildingSMART — IFC Standard: https://www.buildingsmart.org/standards/bsi-standards/industry-foundation-classes/
- buildingSMART — IDS: https://www.buildingsmart.org/standards/bsi-standards/information-delivery-specification-ids/
- IfcOpenShell Python: https://docs.ifcopenshell.org/ifcopenshell-python.html
- IfcTester: https://docs.ifcopenshell.org/ifctester.html
- Autodesk Revit IFC Export API: https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API/files/Revit_API_Developers_Guide/Advanced_Topics/Export/Revit_API_Revit_API_Developers_Guide_Advanced_Topics_Export_IFC_Export_html.html
