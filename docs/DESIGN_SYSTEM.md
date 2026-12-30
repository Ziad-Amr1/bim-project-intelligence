# REKA Design System

## 1. Purpose

The **REKA Design System** is the shared visual and component foundation for the REKA web application (`apps/web`).

It exists to ensure that:

- REKA looks like a **purpose-built engineering and analytics product**, not a generic dashboard template.
- Every developer uses the **same colors, spacing, typography, radii, shadows, and motion rules**.
- Components are **owned by this repository** and can be customized freely.
- Dark and light themes work consistently without rewriting components.
- Arabic and English interfaces (RTL and LTR) are supported from the start.

---

## 2. Design Principles

1. **Engineering tool, not marketing landing page** — prioritize clarity, density, precision, and scanability over decorative hero sections.
2. **Dense, but readable** — tables and metrics carry a lot of project information; typography and spacing must keep them comfortable to read.
3. **Tokens are law** — no ad-hoc colors, border radii, or shadows in feature code. Everything resolves through centralized semantic tokens.
4. **Own your components** — shadcn/ui components live in our codebase and are adapted to REKA's needs.
5. **Calm, focused palette** — graphite neutrals, a restrained blue/teal accent, and clear but non-exaggerated status colors.
6. **Consistent data color language** — chart colors are fixed and semantic across screens; users should not see a metric turn from blue on one page to purple on another.
7. **Bilingual readiness** — layout, fonts, and directionality support both English (LTR) and Arabic (RTL).

---

## 3. Frontend Technology Stack

| Element | Choice | Role |
|---|---|---|
| Framework | **Next.js** (App Router) | Routing, rendering, application shell |
| Language | **TypeScript** | Type safety across UI, API clients, and domain models |
| Styling | **Tailwind CSS + CSS Variables** | Utility styling backed by semantic design tokens |
| Components | **shadcn/ui** | Accessible base primitives that we own and customize |
| Icons | **Lucide React** | Single consistent icon library with tree-shakeable imports |
| Charts | **Plotly** | Analytical charts and interactive data visualization |
| Forms | **React Hook Form + Zod** | Form state management and schema validation |
| Tables | **TanStack Table** | Headless tables with sorting, filtering, and pagination for dense BIM data |
| State | **Zustand** (when needed) | Lightweight client/UI state (e.g., active filters, sidebar state) when local/component state is not enough |
| API Integration | **TanStack Query** | Server state fetching, caching, invalidation, and loading/error states |

---

## 4. Key Technology Decisions

### Why shadcn/ui?

shadcn/ui is not a closed component library package that hides its internals — it provides components whose source code is added directly into our project (`components/ui/`).

This gives us:

- **Full ownership** of markup, styles, behavior, and accessibility.
- The ability to build a **custom REKA Design System on top** instead of shipping a recognizable template look.
- Native compatibility with **Tailwind CSS** and **CSS Variable semantic tokens**.

### Why Lucide React?

- Clean, consistent, stroke-based icon geometry suitable for technical tools.
- First-class React support.
- Tree-shaking: import only the icons you use (`import { Layers } from "lucide-react"`).

**Rule:** Do not mix multiple icon libraries. Lucide is sufficient for REKA's UI.

---

## 5. Frontend Directory Structure

```plaintext
apps/web/
│
├── app/
│   ├── (dashboard)/
│   ├── (auth)/
│   └── globals.css
│
├── components/
│   ├── ui/              # shadcn components (owned & customized)
│   ├── layout/          # Sidebar, Header, WorkspaceShell
│   ├── data-display/    # Tables, Metric/KPI cards, Property lists
│   ├── charts/          # Plotly chart wrappers & themed presets
│   └── feedback/        # Alerts, Empty states, Loading skeletons
│
├── features/
│   ├── overview/        # Project Overview workspace modules
│   ├── projects/
│   ├── models/
│   ├── quantities/
│   ├── quality/
│   └── analytics/
│
├── lib/
│   ├── api/             # Typed API client + TanStack Query hooks
│   └── utils/           # cn() class helper, formatters (numbers, units, dates)
│
└── styles/
    ├── tokens.css       # Raw token primitives (spacing scale, radii, motion, base palette)
    ├── themes.css       # Semantic light/dark theme mappings via CSS variables
    └── typography.css   # Font families, type scale, line heights, numeric styles
```

### Component Layer Rules

- `components/ui/` — thin, reusable, domain-agnostic primitives (Button, Card, Badge, Table, Select, Tabs, Progress, Dialog).
- `components/layout/` — app shell, sidebar navigation between workspaces, top header, breadcrumbs, project/model version switcher.
- `components/data-display/` — composite REKA patterns like `MetricCard`, `StatusBadge`, `DataTable` built on `ui/`.
- `features/<workspace>/` — workspace-specific components and hooks (e.g., `CategoryBreakdownChart`, `MissingPropertiesSummary`).

---

## 6. Design Tokens

### Strict Token Rule

Developers must **never** hardcode arbitrary colors, radii, or shadows directly in components (e.g., `bg-[#1e293b]` or `rounded-[7px]`).

All visual decisions come from centralized tokens so that:

- Updating the theme updates the entire product consistently.
- Contrast and accessibility remain controlled.
- Visual regressions between screens are minimized.

### Token Categories

| Category | Examples | Token Prefix / Variable Convention |
|---|---|---|
| **Colors** | Primary, Surface, Background, Border, Muted, Foreground | `--background`, `--surface`, `--primary`, `--border`, `--muted-foreground` |
| **Typography** | Font family, Size, Weight, Line height | `--font-sans`, `--font-arabic`, `--font-editorial`, `--font-mono` |
| **Spacing** | 4, 8, 12, 16, 24, 32 (px-based scale) | Tailwind spacing scale (multiples of 4px) |
| **Radius** | Small, Medium, Large | `--radius-sm`, `--radius`, `--radius-lg` |
| **Shadows** | Surface, Dropdown, Modal | `--shadow-surface`, `--shadow-dropdown`, `--shadow-modal` |
| **Motion** | Duration, Easing | `--duration-fast`, `--duration-normal`, `--ease-standard` |
| **Charts** | Chart-1 through Chart-6 | `--chart-1` … `--chart-6` |
| **Status** | Success, Warning, Error, Info | `--success`, `--warning`, `--error` (or `--destructive`), `--info` |

### Semantic Tokens via CSS Variables

We follow the shadcn/ui convention of **Semantic Tokens** mapped to CSS Variables:

- Base components reference semantic variables such as `hsl(var(--primary))` or Tailwind theme mappings (`bg-primary`, `text-muted-foreground`, `border-border`).
- Themes (`dark`, `light`) redefine those variable values in `themes.css`.
- Components never branch on theme name in JavaScript just to pick a color — CSS variables handle theme changes.

---

## 7. Visual Direction

### Themes

| Theme | Priority | Use |
|---|---|---|
| **Dark theme** | **Primary (default)** | Default experience for REKA workspaces; inspired by engineering, BIM, and data-analysis tools |
| **Light theme** | **Alternate (supported)** | Full token-driven alternative theme with a user switcher |

### Visual Character

- **Backgrounds:** Neutral **graphite** surfaces — layered with subtle tonal steps between page background, panels/cards, and elevated overlays, separated by crisp 1px borders rather than heavy shadows.
- **Accent:** Calm **blue or teal** accent — used for primary actions, active navigation states, and key interactive highlights, not splashed everywhere.
- **Status colors:** Clear and legible (`Success`, `Warning`, `Error`, `Info`), tuned to feel professional rather than neon or alarming at a glance.
- **Tables:** Dense row heights with comfortable typography, clear column alignment (numbers right-aligned / tabular), sticky headers where appropriate, and unobtrusive hover states.
- **Charts:** Fixed semantic chart palette (`--chart-1` … `--chart-6`), restrained gridlines, direct value labels where helpful, and consistent category-to-color mapping.
- **Layout:** Practical, structured workspace shell — left sidebar for workspaces, top header with project/model context, clean grid of KPIs and analytical panels.

---

## 8. Typography

REKA serves both Arabic- and English-speaking engineering teams. Typography is chosen to support both cleanly, while giving numbers and technical data precision.

| Role | Font | Usage Rule |
|---|---|---|
| Arabic UI | **Cairo** | Primary font for Arabic interface text and Arabic headings |
| Editorial Headings | **Newsreader** | **Editorial headings only** (brand statements, reports, special narrative headers) — not default UI labels, tables, or dense data headings |
| UI Body & Latin Headings | Clean geometric/neo-grotesque sans (e.g., **Inter**) | Default English UI text, navigation, labels, forms |
| Technical Data & Numbers | Clear technical sans / monospace pairing (e.g., **Inter** with `tabular-nums` for metrics and **JetBrains Mono** / **IBM Plex Mono** for IDs, codes, IFC `GlobalId`, and schema tags) | Quantities, KPI figures, units, IFC classes, `GlobalId`s, codes |

### Typography Rules

- **Tabular numerals (`font-variant-numeric: tabular-nums`)** are required in KPI cards, quantities, and numeric table columns so figures align cleanly.
- Establish a compact type scale suited for dense tools (e.g., `12px` captions/labels, `13–14px` body/table text, `16–20px` section headings, `24–30px` KPI figures).
- Support `dir="rtl"` layouts for Arabic with logical CSS properties (`padding-inline-start`, `margin-inline-end`, etc.) rather than hardcoded left/right offsets.

---

## 9. Components & Patterns

### Base Primitives (`components/ui`)

Built from shadcn/ui and styled with REKA tokens:

- `Button` (variants: primary/default, secondary, outline, ghost, destructive; sizes: sm, default, lg, icon)
- `Card` (surface panel with optional header/action/footer)
- `Badge` (status badges, IFC schema tags, category chips)
- `Table` (paired with TanStack Table for sorting/filtering)
- `Progress` (model completeness and processing progress)
- `Skeleton` (loading placeholders)
- `Tabs`, `Select`, `Dialog`, `Input` (added as workspaces need them)

### Data Display Patterns (`components/data-display`)

- **Metric Card (`KpiCard`):** label, large tabular value, unit suffix, optional delta/trend, contextual icon, subtle footer metadata.
- **Status Badge:** maps domain statuses (`processed`, `processing`, `queued`, `failed`, severity levels) to semantic status tokens with both **icon and text**, never color alone.
- **Data Table:** built with TanStack Table — supports text search, category/level filters, column sorting, and pagination.

### Feedback Patterns (`components/feedback`)

- **Empty State:** clear title, brief explanation, and primary action (e.g., "Upload your first IFC model").
- **Error / Alert:** concise error summary, recovery action (retry button), and non-technical wording.
- **Loading State:** skeletons matching final layout dimensions to avoid layout shift.

---

## 10. Accessibility

REKA must be usable in long engineering work sessions and meet accessibility best practices:

1. **Color contrast:** Target **WCAG AA** contrast ratios (4.5:1 for normal text, 3:1 for large text and UI boundaries) in both dark and light themes.
2. **Never rely on color alone:** Pair status colors with labels and/or icons (especially in quality findings and model health).
3. **Keyboard navigation:** All interactive elements (navigation, filters, tabs, table sort buttons, dialogs) must be reachable and operable via keyboard with visible `:focus-visible` rings.
4. **Icon-only buttons:** Always provide `aria-label` or screen-reader-only text (`sr-only`).
5. **Semantic HTML:** Use proper landmarks (`nav`, `main`, `header`), heading hierarchy, and `table` semantics.
6. **Reduced motion:** Respect `prefers-reduced-motion` by minimizing non-essential animations.

---

## 11. First Proving Ground: Project Overview

The **Project Overview** workspace is the first real screen we build.

It is designed to test and validate:

- Dark and light theme tokens
- Typography pairing and numeric legibility
- Sidebar + header layout chrome
- KPI cards, status badges, tables, and chart wrappers
- TanStack Query integration against the FastAPI backend
- Loading, empty, and error states

Only after Project Overview is built and verified do we generalize its patterns to the other workspaces.

---

## 12. References

- [shadcn/ui — Theming](https://ui.shadcn.com/docs/theming)
- [Lucide React Documentation](https://lucide.dev/guide/react)
- [TanStack Table](https://tanstack.com/table/latest)
- [TanStack Query](https://tanstack.com/query/latest)
- [React Hook Form](https://react-hook-form.com/)
- [Zod](https://zod.dev/)
