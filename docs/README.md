# BIM Project Intelligence — Documentation

This folder contains the initial product and technical documentation for **BIM Project Intelligence**, a BIM data and analytics platform designed to complement **RevitAI Studio**.

## Purpose

BIM Project Intelligence turns BIM model data into structured, queryable, and decision-ready project information. The platform focuses on ingestion, normalization, analytics, quality checking, quantity takeoff, and project intelligence rather than in-model authoring.

## Documentation Map

| Document | Description |
|---|---|
| [Product Vision & Requirements](./product-vision-and-requirements.md) | Product rationale, goals, scope, target value, and strategic decisions |
| [System Architecture](./system-architecture.md) | System design, technology stack, repository structure, and integration approach |
| [Data Model](./data-model.md) | Canonical BIM data model, storage strategy, versioning, and traceability |
| [Roadmap & MVP](./roadmap-and-mvp.md) | Delivery phases, MVP scope, acceptance criteria, and validation strategy |

## Product Positioning

The recommended product structure is an ecosystem of two independent products with a clear integration contract:

- **RevitAI Studio** — authoring, automation, and in-Revit assistance.
- **BIM Project Intelligence** — BIM data extraction, analytics, quality, quantities, cost, and project control.

The two products should integrate through open standards and documented APIs, not through shared internal code or a shared database.

## Core Strategic Decisions

1. Build BIM Project Intelligence as a **separate repository** from RevitAI Studio.
2. Use **IFC as the primary exchange layer** to avoid a Revit-only platform.
3. Start with a **reliable, testable data engine** before adding AI features.
4. Treat **model versioning** and **data quality** as foundational capabilities, not later add-ons.
5. Prefer a **modular monolith + background worker** over premature microservices.

## Status

This documentation captures the initial planning baseline. The recommended next step is to finalize:

- Product Requirements Document (PRD)
- System Architecture Specification
- Technical Roadmap
- Database schema and migration plan
- API contracts and data acceptance tests

before implementation begins.
