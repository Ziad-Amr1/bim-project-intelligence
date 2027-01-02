# REKA Website Motion System & Micro-Interactions Reference

All motion primitives are built on centralized CSS tokens in [`apps/web/styles/motion.css`](../apps/web/styles/motion.css) with zero extra animation libraries, full keyboard accessibility, and strict `prefers-reduced-motion: reduce` support.

## Motion Tokens

| Token | Value | Usage |
|---|---|---|
| `--motion-fast` | `140ms` | Press feedback, validation pops, selection toolbar |
| `--motion-standard` | `240ms` | Fade-in reveals, swipe snap-back, step badges |
| `--motion-extended` | `420ms` | Theme circular reveal, empty-state reveal, step connectors |
| `--ease-out` | `cubic-bezier(0.16, 1, 0.3, 1)` | Entrances and progress reveals |
| `--ease-in-out` | `cubic-bezier(0.4, 0, 0.2, 1)` | Shimmer and symmetric state transitions |
| `--ease-spring` | `cubic-bezier(0.34, 1.56, 0.64, 1)` | Elastic overscroll return and micro-pop feedback |

## Implemented Micro-Interactions (11 / 11 Mapped)

| # | Interaction | Component / Location | Product Use Case | Accessibility & Reduced Motion |
|---|---|---|---|---|
| 1 | **Theme Transition Reveal** | `components/layout/theme-toggle.tsx` | Circular View Transition reveal originating from click `(x, y)` with instant fallback when unsupported | Bypassed under `prefers-reduced-motion` |
| 2 | **Connected Progress Indicators** | `components/motion/connected-steps.tsx` in `features/projects/projects-workspace.tsx` | Real 3-stage IFC pipeline (`Select IFC` → `Upload %` → `Extract`) | `aria-current="step"`, real state only |
| 3 | **Skeleton Loading Transitions** | `components/motion/skeleton.tsx` in `features/projects/` & `features/diagnostics/` | Matching card skeletons + smooth `reka-fade-in` | `role="status"`, shimmer disabled on reduced motion |
| 4 | **Real-Time Input Feedback** | `features/projects/projects-workspace.tsx` | Live `onTouched`/`onChange` validation with valid badge & `aria-invalid` (no artificial password field added; local REKA has no password auth) | `aria-describedby`, `role="alert"` |
| 5 | **Elastic Overscroll** | `components/motion/elastic-scroll-area.tsx` in `features/diagnostics/diagnostics-workspace.tsx` | Subtle wheel boundary rubber-band resistance on Recent Errors list | Preserves native scroll; disabled on reduced motion |
| 6 | **Swipe Actions** | `components/motion/swipe-action-card.tsx` in `features/projects/projects-workspace.tsx` | Left-swipe on project cards reveals contextual Delete action with threshold & snap-back | Keeps visible Trash button + keyboard navigation |
| 7 | **Hold-to-Confirm** | `components/motion/hold-to-confirm-button.tsx` in `features/projects/projects-workspace.tsx` | Permanent Delete Project confirmation dialog (1.1s fill, immediate release-cancel) | Supports keyboard `Space`/`Enter` hold |
| 8 | **Contextual Floating Toolbar** | `components/motion/selection-toolbar.tsx` in `features/diagnostics/diagnostics-workspace.tsx` | Viewport-clamped Copy toolbar when selecting Diagnostic IDs or error text | Dismisses on `Escape`, collapse, or click outside |
| 9 | **Particle Completion Feedback** | `components/motion/particle-burst.tsx` in `features/projects/` & `features/diagnostics/` | 10-particle CSS burst triggered ONLY after successful Project create, IFC upload, or Diagnostic ZIP export | Disabled under `prefers-reduced-motion` |
| 10 | **Multi-Selection Stacking** | `features/projects/projects-workspace.tsx` (IFC Dropzone) | Selecting/dropping multiple `.ifc` files renders a stacked file deck with count badge and drop-target glow | Keyboard accessible file input (`multiple`) |
| 11 | **Natural Empty-State Transitions** | `components/feedback/empty-state.tsx` | Smooth `reka-empty-reveal` when collections become empty (never shown while loading) | Instant reveal under `prefers-reduced-motion` |
