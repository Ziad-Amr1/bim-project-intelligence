# Product Identity

## 1. Purpose

This document defines the product identity of the platform in repository `bim-project-intelligence`: its official brand, target users, the problem it solves, its application structure, and the products it integrates with. For the file-by-file brand asset inventory and integration map, see [BRAND_ASSETS.md](./BRAND_ASSETS.md).

The goal is to treat the platform as a **real software product with an identity, visual design, and clear software architecture**, rather than a repository that merely contains code.

---

## 2. Brand vs. Repository Identity

We separate **Product Identity** from **Repository Identity**:

| Layer | Value | Role |
|---|---|---|
| Product Brand | **REKA** | Official product brand displayed in UI, launcher, and brand artwork |
| Product Descriptor | **BIM Project Intelligence Platform** | Explains what the product is |
| Lockup Tagline | `BIM PROJECT INTELLIGENCE PLATFORM` | Micro-caps tagline embedded in official lockups (and repeated as HTML text in the login brand panel) |
| Positioning Tagline | **Understand your building. Transform your project data.** | Product positioning statement |
| GitHub Repository Name | `bim-project-intelligence` | Developer-facing repository name |

### Official Product Lockup

The official lockups live in `branding/logo/dark/REKA-primary-dark.svg` (dark surfaces) and `branding/logo/light/REKA-primary-light.svg` (light surfaces), with monochrome (`REKA-monochrome-white`, `REKA-monochrome-black`) and monogram (`REKA-monogram`) variants. Lockup composition (monogram pillars + `REKA` wordmark + `BIM PROJECT INTELLIGENCE PLATFORM` micro-caps tagline) is fixed artwork — never rearrange, recolor, stretch, or crop it.

- Inside the app UI, users see **REKA** as the product name.
- On GitHub and in developer documentation, `bim-project-intelligence` remains the descriptive repository name.

### Why This Separation Is Useful

1. **REKA** is short and easy to build a visual identity around (logo, wordmark, color system, UI chrome).
2. The repository name is descriptive and immediately clear to developers searching for BIM/IFC tooling.
3. We can evolve or expand the product family — or add new products — without renaming the repository.
4. A brand name does not have to spell out every feature; the descriptor (`BIM Project Intelligence Platform`) carries that job.

---

## 3. Naming Status: Official Brand vs. Legal Trademark Clearance

> **Important:** **REKA** is now the **official product brand** supplied by the project owner (brand kit in `branding/` and `github/`, integrated across the product). It is **not a trademark-cleared or registered trademark**.

Using **REKA** as the official product brand in an open-source alpha pre-release does **not** mean exclusive commercial trademark rights to the name are secured.

### Known Conflicts / Existing Uses

Preliminary searches have already surfaced existing uses of the name:

- **Reka UI** — an open-source UI component library (`reka-ui.com`).
- **REKA App Builder** — an application development platform.
- Other trademarks, software products, and commercial brands using "REKA".

### Requirements Before Commercial Adoption

Before using **REKA** as a paid or commercially marketed brand, the owner must verify:

1. **Existing usage in AEC and software** — check competing or adjacent products in architecture, engineering, construction, BIM, and general software.
2. **Trademark availability** — perform formal clearance in target markets and relevant trademark classes (especially software/SaaS and construction technology), and file registrations if appropriate.
3. **Domain availability** — check availability and cost of appropriate domains (`.com`, `.io`, `.app`, country domains as needed).
4. **Confusion risk** — assess how closely conflicts sit to target users (for example, a UI component library named Reka UI is adjacent to web/software tooling).

Until that clearance is complete:

- `REKA` is used consistently as the **official product brand** with its official visual assets, not as a UI placeholder codename.
- Documentation and release notes carry an accurate **trademark status** note in legal/limitations sections (never claiming registration or clearance) rather than repeating UI codename disclaimers.
- The canonical product descriptor remains **BIM Project Intelligence Platform**.
- No domain purchases or trademark filings are implied by the visual brand integration.

---

## 4. Product Definition

**REKA (BIM Project Intelligence Platform)** is a BIM data and project intelligence platform that ingests BIM models (primarily via IFC), converts them into a structured canonical database, and enables teams to explore, audit, measure, compare, and analyze their projects.

It is **not** just a dashboard that displays counts of walls and doors. It is a **BIM Data Pipeline + Analytics Workspace** that turns engineering model files into decision-ready project information.

---

## 5. The Problem We Solve

BIM and project teams work with complex models exported from tools such as Revit, but struggle to:

- **Understand model content quickly** without opening heavy authoring software.
- **Find missing or invalid information** that breaks downstream workflows.
- **Extract reliable quantities** with known units and traceable sources.
- **Track model changes between versions** (added, deleted, or modified elements).
- **Collaborate across tools** when authoring happens in Revit, auditing happens in spreadsheets, and coordination happens in disconnected channels.

REKA solves this by turning IFC files into a queryable, versioned, auditable project database and exposing it through purpose-built engineering workspaces.

---

## 6. Target Users

The end user of REKA's frontend is **not a developer calling an API**. The primary users are:

| User | What They Need From REKA |
|---|---|
| **BIM Engineer / BIM Modeler** | Understand model content, inspect elements and properties, identify missing parameters |
| **BIM Manager / BIM Coordinator** | Audit model quality, enforce information requirements (IDS), track issues across submissions |
| **Project Manager** | Clear project KPIs, summaries, version changes, and progress insights |
| **Quantity Surveyor / Cost Engineer** | Reviewable quantity takeoff, BOQ foundations, and traceable units |
| **Project Controls / Data Analyst** | Filters, comparisons, and exportable project analytics |

Because end users work visually with project data, **REKA must have a complete frontend application**, not only an API.

---

## 7. Application Structure: Workspaces

The REKA frontend is organized into **Workspaces**, each serving a distinct user workflow:

| Workspace | Purpose | Primary Contents |
|---|---|---|
| **Overview** | Project KPIs and summaries | Project health summary, element statistics, areas/volumes, material summary, missing data highlights, recent versions |
| **Projects** | Project and model management | Project list/details, linked BIM models, disciplines, model metadata |
| **Model Explorer** | Elements, properties, levels, materials | Filterable element table, category/level/type facets, property sets and quantity sets inspection |
| **Quantities & Cost** | QTO, BOQ and cost estimation | Quantity takeoff tables, material quantities, exports, and (later phases) BOQ and unit cost mapping |
| **Quality & Validation** | IDS checks and quality findings | Information requirement checks, missing properties, consistency rules, severity filters, quality findings |
| **Model Versions** | Revision comparison | Version history, version-to-version comparison (added/removed/changed elements) |
| **Analytics** | Project data visualization | Deeper charts, trends, distributions, and cross-category analysis |

**Key takeaway:** REKA needs a complete application UI designed around workflows — not a single dashboard page.

### Delivery Sequencing

We lock the **Backend Architecture** and **Design System** first, then build the **first real screen: Project Overview**.

**Project Overview** is the proving ground for:

- Visual identity (colors, typography, dark/light themes, density)
- Core design system components (cards, tables, badges, charts, layout chrome)
- API integration patterns (TanStack Query + FastAPI)

Once Project Overview validates these patterns, they are generalized to the remaining workspaces.

---

## 8. Products We Integrate With

REKA is part of a broader BIM ecosystem rather than a standalone silo.

### Primary Integration Partner: RevitAI Studio

| Product | Domain | Responsibility |
|---|---|---|
| **RevitAI Studio** | Authoring & Automation | Works inside Revit: creates/modifies elements, furniture layout, stairs & documentation, in-Revit model validation, executes commands, supports design decisions |
| **REKA (BIM Project Intelligence)** | Data & Analytics | IFC ingestion, model database, quantity takeoff, quality analytics, revision comparison, cost analysis, project intelligence |

### Integration Layer

Integration between REKA and RevitAI Studio (or any other authoring tool) happens exclusively through:

- **IFC** — model exchange
- **REST API** — documented ingestion and query endpoints (`/api/v1/...`)
- **Versioned Data Contracts** — stable request/response schemas stored in `packages/contracts`
- **BCF** — issue/finding exchange (so quality findings can be routed back to authoring tools)

### Boundary Rules

- No shared database with RevitAI Studio.
- No direct dependency on RevitAI Studio's internal source code.
- REKA is not Revit-only: IFC allows models from any IFC-capable authoring tool.

---

## 9. Brand Usage Summary

- **Product name in UI:** `REKA` (official lockups and marks from `branding/`)
- **Descriptor:** `BIM Project Intelligence Platform`
- **Lockup tagline:** `BIM PROJECT INTELLIGENCE PLATFORM`
- **Positioning tagline:** `Understand your building. Transform your project data.`
- **Primary accent / action palette:** Primary Purple `#8B5CF6` (accents), Deep Purple `#6D28D9` (primary filled buttons & light primary), Soft Lavender `#A78BFA` (dark primary text), Off White `#F3F1ED` (light canvas / dark text), Core Dark `#110F1C` (dark canvas)
- **Brand rules:** never modify logo artwork, colors, proportions, or clear space; preserve official backgrounds; keep semantic status colors distinct from brand purple
- **Legal status:** official brand, trademark clearance/registration not yet completed (see Section 3)
- **Repository:** `bim-project-intelligence`
- **Core Python package name:** `reka_core`
- **Full inventory & missing variants:** [BRAND_ASSETS.md](./BRAND_ASSETS.md)
