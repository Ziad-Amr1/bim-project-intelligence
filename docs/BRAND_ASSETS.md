# REKA Brand Assets — Inventory, Integration Map, and Missing Variants

This document is the authoritative record of the official **REKA** brand kit supplied by the project owner, where each original file lives, where each staged derivative or byte-identical copy is used, what was intentionally excluded, and which brand variants were **not** supplied.

> **Rules enforced**
> - Originals in `branding/` and `github/` are never recolored, redrawn, cropped, stretched, moved, or deleted. Derivative sizes in `launcher/assets/` are proportional LANCZOS resizes only (backgrounds and aspect ratios preserved).
> - Web copies in `apps/web/public/branding/` and `apps/web/app/favicon.ico` are **byte-identical** (SHA-256 verified by `scripts/prepare_brand_assets.py`) to their originals.
> - Web UI serves original SVGs directly from `public/` via `next/image` with `unoptimized` (no sharp image-optimizer dependency, no runtime network requests, works offline).
> - `branding/` and `github/` are committed to version control so clean clones and CI have the official source files.

---

## 1. Source locations and excluded files

### Official REKA sources (tracked in this repository)

| Source directory | Files | Role |
|---|---|---|
| `branding/logo/` | 10 files (5 SVG + 5 PNG) | Primary lockups (`dark`, `light`), monochrome lockups (`monochrome-white`, `monochrome-black`), standalone pillars monogram (`dark`) |
| `branding/icons/` | 7 files (2 SVG, 4 PNG, 1 ICO) | App icon (`REKA-app-icon-512`) and favicon set (`favicon.ico` multi-size 16/32/48, `16x16`, `32x32`, `apple-touch-icon` 180, `favicon-simplified.svg`) |
| `branding/backgrounds/` | 10 files (5 SVG + 5 PNG, 1920x1080) | Five official background artworks (`dark-architectural`, `light-architectural`, `minimal-no-logo`, `purple-geometric`, `wordmark-integrated`) |
| `github/` | 7 files (4 SVG + 3 PNG) | Repository/social artwork: `README-banner` (SVG + 1280x320 PNG), `section-divider.svg` (1280x24, SVG only), `social-preview` (SVG + 1280x640 PNG), `technical-header` (SVG + 1280x160 PNG) |

Total original files in repository packs: **34 files** (`27` in `branding/` = 10 logo + 7 icon + 10 background files, plus `7` in `github/`).

### Reference-only brand boards (NOT committed, NOT app assets)

Located in the owner's local Downloads folder, used only to read palette hex values, pillar labels, and typography suggestions:

- `%USERPROFILE%\Downloads\REKA Brand Identity Guidelines Board.png` — palette swatches (`#8B5CF6`, `#6D28D9`, `#F3F1ED`, `#0E0E14`, `#687280`), "Brand Suggestion" typography (Sora + IBM Plex Sans), logo construction/do-don't guidance.
- `%USERPROFILE%\Downloads\REKA Architectural Intelligence Brand Board.png` — architectural positioning and the three pillars: `Architecture & BIM`, `Data & Intelligence`, `Project & Build`.

### Excluded non-REKA files in Downloads (never copied, never modified)

Several image files in `%USERPROFILE%\Downloads` belong to an unrelated yellow/black brand (`#FFD200` yellow) and were **excluded** from this integration:

- `Dark Logo Asset.png`
- `Light Logo Asset.png`
- `logo.webp`, `logo-1.webp` (and other generic `logo*.webp` files)
- `logo.psd`

Only files from `branding/`, `github/`, and the two REKA-named brand boards above were used.

---

## 2. Official palette and measured contrast

### Palette roles

| Color name (board) | Hex | Application role |
|---|---|---|
| Primary Purple | `#8B5CF6` | `--brand` accent bars, active nav indicator, focus accent (`--ring` in dark), chart-1 in dark, splash/launcher top accent, monogram accent |
| Deep Purple | `#6D28D9` | Primary filled button background (`--primary-strong` in BOTH themes), light theme `--primary` (links, active text, badges), `accent-color` in launcher |
| Primary Purple Hover (derived darker step) | `#5B21B6` | `--primary-strong-hover` and launcher `Accent.TButton` pressed/active background |
| Soft Lavender | `#A78BFA` | Dark theme `--primary` text/link/active-nav color (replaces raw `#8B5CF6` for small text in dark mode because `#8B5CF6` on `#110F1C` is 4.47:1, just under WCAG AA 4.5:1) |
| Off White | `#F3F1ED` | Light theme `--background`, dark theme `--foreground`, primary button text (`--primary-strong-foreground`), exact fill of `REKA-monochrome-white` |
| Charcoal | `#0E0E14` | Deepest console surface (launcher log viewer background) |
| Core Dark (verified asset fill) | `#110F1C` | Dark theme `--background`, launcher window/splash background, exact baked background rect of `REKA-primary-dark`, exact fill of `REKA-monochrome-black` |
| Elevated Dark Surfaces | `#16122A` / `#1F183D` | Dark `--surface` (cards/panels) / launcher cards and elevated inputs |
| Primary Tint (dark) | `#2A2148` | Dark `--primary-muted` (icon tiles, selected chips) |
| Primary Tint (light) | `#F1ECFD` | Light `--primary-muted` |
| Border Dark | `#2E2948` | Dark `--border` and launcher borders |
| Muted Text (light / dark) | `#47445C` / `#A4A0BA` | `--muted-foreground` (replaces Stone Gray `#687280` for small body text) |
| Stone Gray (board neutral) | `#687280` | Retained on the brand board as a neutral reference; **not** used for small body text because its contrast is 4.32:1 on `#F3F1ED` and 3.88:1 on `#110F1C` (below 4.5:1 AA normal text) |

### Verified WCAG contrast ratios (computed from sRGB relative luminance)

| Foreground on Background | Ratio | WCAG AA normal text (4.5:1) |
|---|---|---|
| `#F3F1ED` on `#6D28D9` (filled primary button) | **6.3:1** | Pass |
| `#F3F1ED` on `#5B21B6` (primary button hover) | **7.96:1** | Pass |
| `#6D28D9` on `#F3F1ED` (light `--primary` text) | **6.3:1** | Pass |
| `#6D28D9` on `#F1ECFD` (light active nav pill) | **6.14:1** | Pass |
| `#A78BFA` on `#110F1C` (dark `--primary` text) | **6.96:1** | Pass |
| `#A78BFA` on `#16122A` (dark `--primary` on card surface) | **6.69:1** | Pass |
| `#A78BFA` on `#2A2148` (dark `--primary` on `primary-muted`) | **5.47:1** | Pass |
| `#16122A` on `#A78BFA` (dark primary-foreground on lavender badge) | **6.69:1** | Pass |
| `#F3F1ED` on `#110F1C` (default dark body text) | **16.79:1** | Pass |
| `#47445C` on `#F3F1ED` (light muted text) | **8.28:1** | Pass |
| `#A4A0BA` on `#110F1C` / `#16122A` (dark muted text) | **7.5:1** / **7.21:1** | Pass |
| `#8B5CF6` on `#110F1C` (brand accent vs dark bg) | **4.47:1** | Pass 3:1 non-text; borderline for small text (hence `#A78BFA` for text) |
| `#F3F1ED` on `#8B5CF6` (white/off-white text on Primary Purple) | **3.75:1** | **Fails normal text** — never use `#8B5CF6` as small-text button background; use `#6D28D9` |

Semantic status colors (`success`, `warning`, `error`, `info` / `--status-*`, `--destructive`) are **preserved** from the design system — brand purple never replaces error red, success green, or warning amber.

---

## 3. Complete original asset inventory

### 3.1 `branding/logo/` (10 files)

Lockup geometry (all full lockups are 5:2 aspect ratio: `1600x640` PNG / `800x320` viewBox SVG): visible band spans x `164..1439`, y `104..535` (out of 1600x640); `REKA` wordmark is y `230..375` (~23% of canvas height), tagline `BIM PROJECT INTELLIGENCE PLATFORM` is y `413..428` (~2.5% of canvas height — intentionally micro-scale). Never stretch to non-5:2 aspect ratios.

| Original file | Dimensions / bytes | Verified colors / transparency | Web staged copy (byte-identical) | Where used |
|---|---|---|---|---|
| `branding/logo/dark/REKA-primary-dark.svg` | 15,382 B (viewBox 5:2) | Primary lockup for dark surfaces; transparent outer bg (pillars purple gradients, `REKA` off-white, tagline `#A4A0BA`) | `apps/web/public/branding/logo/REKA-primary-dark.svg` | `BrandLockup` dark theme (sidebar masthead); login left brand panel (`#110F1C`) |
| `branding/logo/dark/REKA-primary-dark.png` | 1600x640 RGB, 42,184 B | **Baked `#110F1C` background rect** (RGB, not transparent) — only place on exact `#110F1C` | `apps/web/public/branding/logo/REKA-primary-dark.png` | Fallback/reference in `public/`; source for launcher PNG derivatives |
| `branding/logo/dark/REKA-monochrome-white.svg` | 2,824 B | Single fill **`#F3F1ED`** on transparent (verified in path fill) | `apps/web/public/branding/logo/REKA-monochrome-white.svg` | Available for dark/purple-deep monochrome contexts; `logo-monochrome-white-480.png` derivative source |
| `branding/logo/dark/REKA-monochrome-white.png` | 1600x640 RGBA, 18,740 B | Fill `#F3F1ED` on transparent | Not needed in web (SVG staged; originals kept) | Source for `launcher/assets/logo-monochrome-white-480.png` |
| `branding/logo/dark/REKA-monogram.svg` | 4,320 B | Pillars-only monogram (no text), tuned for dark surfaces (light cream upper facets) | `apps/web/public/branding/logo/REKA-monogram.svg` | `BrandMark` (`variant="monogram"`) — monogram chip on Overview banner dark badge, optional accents |
| `branding/logo/dark/REKA-monogram.png` | 512x512 RGBA, 18,901 B | Pillars-only monogram, transparent | Not staged (SVG staged; `REKA-app-icon-512` used as default mark) | Original retained in pack |
| `branding/logo/light/REKA-primary-light.svg` | 15,451 B | Primary lockup for light surfaces (transparent bg; dark wordmark `#110F1C`, tagline `#687280`/dark grey) | `apps/web/public/branding/logo/REKA-primary-light.svg` | `BrandLockup` light theme (sidebar masthead on `#F3F1ED`) |
| `branding/logo/light/REKA-primary-light.png` | 1600x640 RGBA, 40,618 B | Transparent bg, dark-tuned lockup | `apps/web/public/branding/logo/REKA-primary-light.png` | Staged alongside SVG |
| `branding/logo/light/REKA-monochrome-black.svg` | 2,936 B | Single fill **`#110F1C`** (not `#000000`) on transparent | `apps/web/public/branding/logo/REKA-monochrome-black.svg` | Available for light monochrome contexts; verified `#110F1C` |
| `branding/logo/light/REKA-monochrome-black.png` | 1600x640 RGBA, 19,009 B | Fill `#110F1C` on transparent | Not staged (SVG staged) | Original retained in pack |

### 3.2 `branding/icons/` (7 files)

| Original file | Dimensions / bytes | Notes | Staged location(s) | Where used |
|---|---|---|---|---|
| `branding/icons/app/REKA-app-icon-512.svg` | 4,509 B | Purple rounded-square app tile with monogram (self-contained contrast on light or dark) | `apps/web/public/branding/icons/REKA-app-icon-512.svg` | `BrandMark` default (`variant="app-icon"`): collapsed sidebar masthead, login right panel (`size={40}`), header breadcrumb companion, loading state, empty-state fallback, `app/not-found.tsx`, `app/error.tsx` |
| `branding/icons/app/REKA-app-icon-512.png` | 512x512 RGBA, 21,662 B | Same app icon raster | `apps/web/public/branding/icons/REKA-app-icon-512.png` | Web manifest 512 icon; source for launcher `icon-256.png` and `icon-64.png` |
| `branding/icons/favicon/favicon-simplified.svg` | 1,160 B | Small-size-optimized simplified monogram | `apps/web/public/branding/icons/favicon-simplified.svg` | `metadata.icons.icon` (primary SVG icon); `BrandMark` `variant="favicon-simplified"` in header breadcrumb (`size={15}`) |
| `branding/icons/favicon/favicon-16x16.png` | 16x16 RGBA, 759 B | 16px favicon | `apps/web/public/branding/icons/favicon-16x16.png` | `metadata.icons.icon` 16px entry; manifest 16px icon |
| `branding/icons/favicon/favicon-32x32.png` | 32x32 RGBA, 1,558 B | 32px favicon | `apps/web/public/branding/icons/favicon-32x32.png` | `metadata.icons.icon` 32px entry; manifest 32px icon |
| `branding/icons/favicon/apple-touch-icon.png` | 180x180 RGBA, 10,792 B | Apple touch icon | `apps/web/public/branding/icons/apple-touch-icon.png` | `metadata.icons.apple` |
| `branding/icons/favicon/favicon.ico` | 4,909 B, embedded sizes **16x16, 32x32, 48x48** | Multi-resolution Windows/browser ICO | `apps/web/app/favicon.ico` AND `apps/web/public/branding/icons/favicon.ico` | `apps/web/app/favicon.ico` is Next.js App Router file convention → served automatically at `/favicon.ico` with HTTP 200 |

### 3.3 `branding/backgrounds/` (10 files)

All PNG originals are 1920x1080 RGB. Web stages and uses the **SVG** versions (crisp at any DPI, tiny file sizes 618 B–6 KB, byte-identical). SVGs contain a `viewBox` but no fixed `width`/`height` attributes — rendered with explicit `width`/`height` props (`1920x1080`, `fill`) and `object-cover` / `object-center`.

| Original SVG (and matching 1920x1080 PNG) | Artwork summary | Web staged SVG | Where used |
|---|---|---|---|
| `branding/backgrounds/bg-dark-architectural.svg` (`.png` 16,680 B) | `#110F1C` base, right-side architectural vertical pillars and fine lines | `apps/web/public/branding/backgrounds/bg-dark-architectural.svg` | Overview `Project Context Banner` (dark theme), login page background (dark) |
| `branding/backgrounds/bg-light-architectural.svg` (`.png` 12,658 B) | `#F3F1ED` base, `#E2DFEB` lines at 0.75 opacity every 120px, architectural grid lines | `apps/web/public/branding/backgrounds/bg-light-architectural.svg` | Overview `Project Context Banner` (light theme), login page background (light) |
| `branding/backgrounds/bg-minimal-no-logo.svg` (`.png` 8,747 B) | `#110F1C` base, 6px `#8B5CF6` top bar, 80px-inset `#2E2948` border rectangle | `apps/web/public/branding/backgrounds/bg-minimal-no-logo.svg` | Source for `launcher/assets/splash-bg-880.png` (launcher splash frame) |
| `branding/backgrounds/bg-purple-geometric.svg` (`.png` 26,800 B) | `#141026` base, `#8B5CF6` lines at 0.2 opacity every 96px, geometric diagonals | `apps/web/public/branding/backgrounds/bg-purple-geometric.svg` | Staged in web `public/` for hero/branding surfaces (HTTP 200 verified) |
| `branding/backgrounds/bg-wordmark-integrated.svg` (`.png` 17,040 B) | Dark background with integrated brand wordmark artwork | `apps/web/public/branding/backgrounds/bg-wordmark-integrated.svg` | Staged in web `public/` for cover/social surfaces (HTTP 200 verified); note: embedded large artwork means place at large sizes, never as small card texture |

### 3.4 `github/` (7 files)

| Original file | Dimensions / bytes | Where used | Portable ZIP inclusion |
|---|---|---|---|
| `github/README-banner.svg` | viewBox 1280x320, 17,703 B | `README.md` top hero banner (`width=1280 height=320` explicit) | `github/README-banner.svg` |
| `github/README-banner.png` | 1280x320 RGB, 26,695 B | Raster fallback of README banner (kept available alongside SVG) | `github/README-banner.png` |
| `github/section-divider.svg` | viewBox 1280x24, 723 B (lines `#2E2948` + diamond `#8B5CF6`) — **SVG only in pack, no PNG supplied** | `README.md` section dividers between hero, identity table, and sections | `github/section-divider.svg` |
| `github/technical-header.svg` | 1280x160 (viewBox 1280x160), 31,817 B (`#181527` bg + 6px `#8B5CF6` left accent bar) | `ARCHITECTURE.md` header banner; referenced in `docs/marketing/02-technical-architecture-deep-dive.md` | Not needed by README in zip (kept in repo) |
| `github/technical-header.png` | 1280x160 RGB, 12,157 B | Raster counterpart kept in pack | Kept in repo |
| `github/social-preview.svg` | viewBox 1280x640, 40,019 B | Vector source of GitHub social card | Kept in repo |
| `github/social-preview.png` | 1280x640 RGB, 39,255 B | (1) Byte-identical copy at `apps/web/public/branding/social-preview.png` → web Open Graph `og:image` and Twitter `summary_large_image` (`app/layout.tsx`). (2) Linked in `docs/RELEASE_NOTES_0.2.0-alpha.1.md`. (3) **Must also be uploaded manually** as the GitHub repository Social Preview image (see Section 6). | `web/public/branding/social-preview.png` inside `web/` |

---

## 4. Launcher derivative assets (`launcher/assets/`)

Generated by `scripts/prepare_brand_assets.py` from originals using Pillow **LANCZOS** proportional resampling only (no cropping, recoloring, background flattening change, or stretching). They are committed so PyInstaller builds do not require Pillow. Pillow is **never** imported by `launcher/reka_launcher.py` at runtime (uses native `tk.PhotoImage` for PNG and `.ico` via `iconbitmap`).

| Derived file | Size / format | Source original | Use |
|---|---|---|---|
| `reka-icon.ico` | 40,176 B, sizes **16, 24, 32, 48, 64, 128, 256** | `branding/icons/app/REKA-app-icon-512.png` (re-encoded multi-size ICO) | PyInstaller `--icon` on BOTH `reka-api.exe` and `REKA-Launcher.exe`; runtime `window.iconbitmap(default=...)`; staged `assets/reka-icon.ico` |
| `icon-256.png` | 256x256 RGBA | `REKA-app-icon-512.png` | `window.iconphoto(True, photo)` (taskbar/window icon fallback and modern PNG icon path) |
| `icon-64.png` | 64x64 RGBA | `REKA-app-icon-512.png` | Secondary fallback icon |
| `logo-header-320.png` | 320x128 RGB (5:2) | `branding/logo/dark/REKA-primary-dark.png` | Launcher main window left masthead (`tk.Label` on `#110F1C`, blends seamlessly with baked background) |
| `logo-primary-400.png` | 400x160 RGB (5:2) | `REKA-primary-dark.png` | Centerpiece logo on launcher startup splash |
| `logo-primary-600.png` | 600x240 RGB (5:2) | `REKA-primary-dark.png` | Larger high-DPI logo derivative available in `launcher/assets/` |
| `logo-monochrome-white-480.png` | 480x192 RGBA (5:2) | `branding/logo/dark/REKA-monochrome-white.png` | Transparent monochrome lockup derivative for dark/purple surfaces |
| `splash-bg-880.png` | 880x495 RGB (16:9, exact 1920/1080 ratio) | `branding/backgrounds/bg-minimal-no-logo.png` | Splash window background (`880x495` Toplevel) |

**Double availability in portable mode:** PyInstaller bundles `launcher/assets` into the onefile executable (`--add-data "<launcher/assets>;assets"`, extracted under `sys._MEIPASS/assets`), AND `scripts/stage_portable.py` copies `launcher/assets` into `<stage>/assets/`. `brand_asset_path()` checks `sys._MEIPASS/assets`, then `app_base_dir()/assets`, then `launcher/assets` in source. `run_doctor()` reports `brand_assets.all_present`.

---

## 5. Web brand integration map (file by file)

| Surface | File(s) | Implementation |
|---|---|---|
| Theme tokens (light & dark) | `apps/web/styles/themes.css` | Official purple/dark/off-white HSL channels; `--brand`, `--primary`, `--primary-muted`, `--primary-strong`, `--primary-strong-foreground`, `--primary-strong-hover`; semantic status colors preserved; purple-tinted shadows |
| Tailwind color exposure | `apps/web/tailwind.config.ts` | `brand`, `primary.strong`, `primary.strong-foreground`, `primary.strong-hover` mapped to CSS variables |
| Primary buttons | `apps/web/components/ui/button.tsx` | `default` variant = `bg-primary-strong text-primary-strong-foreground hover:bg-primary-strong-hover` (`#6D28D9` / `#F3F1ED` / `#5B21B6` in both themes — WCAG AA 6.3:1); `outline` hover tint uses `primary-muted` and `primary/40` border |
| Logo components | `apps/web/components/brand/brand-logo.tsx` | `BrandLockup` (theme-adaptive `REKA-primary-light`/`REKA-primary-dark` or fixed `onDarkSurface`, `aspectRatio: "5 / 2"`, explicit width/height) and `BrandMark` (`app-icon`, `monogram`, `favicon-simplified`) via `next/image` `unoptimized` |
| Sidebar masthead & nav | `apps/web/components/layout/sidebar.tsx` | Top `h-0.5 bg-brand` accent bar, masthead on `#F3F1ED` (light) / `#110F1C` (dark) with `BrandLockup width={168}`; collapsed shows `BrandMark` (`size={34}`); active nav `bg-primary/10 text-primary` + start indicator `bg-brand`; footer `REKA · BIM Project Intelligence Platform` + `v0.2.0-alpha.1 · Alpha` (codename badge removed) |
| Header breadcrumb | `apps/web/components/layout/header.tsx` | `BrandMark` (`favicon-simplified`, 15px) + `REKA` (`text-primary`) crumb prefix |
| App shell routing | `apps/web/components/layout/app-shell.tsx` | `usePathname()` returns bare `min-h-screen` wrapper on `/login` (no sidebar/header chrome); full workspace shell on all 7 dashboard routes |
| Metadata, icons, manifest, OG | `apps/web/app/layout.tsx`, `apps/web/public/manifest.webmanifest`, `apps/web/app/favicon.ico` | `metadataBase` `http://127.0.0.1:3000`, title template `"%s \| REKA"`, explicit `icons` (SVG, 32px, 16px, apple-touch-icon), `manifest: "/manifest.webmanifest"`, `openGraph` `/branding/social-preview.png` (1280x640), `twitter` `summary_large_image`, `viewport.themeColor` `#110F1C`/`#F3F1ED` |
| Workspace Access (`/login`) | `apps/web/app/(auth)/login/page.tsx` | Official architectural background SVGs (light/dark), split card: left `#110F1C` brand panel with `BrandLockup` (`onDarkSurface`), HTML tagline, three official pillars (`Architecture & BIM`, `Data & Intelligence`, `Project & Build` — labels from official brand board, HTML text not edited into logo artwork), version; right panel `BrandMark`, `<h1>REKA Workspace Access</h1>`, exact copy `"Authentication is not enabled in this local development build. Open the workspace directly."`, `Continue to Project Overview` button → `/` |
| Overview context banner | `apps/web/features/overview/overview-workspace.tsx` | `Project Context Banner` with official dark/light architectural `<Image unoptimized>` background, top `bg-brand` 4px bar, monogram chip on dark surface before project code badge; KPI strings (`148`, `1,872.3`, `Rev`) unchanged |
| Loading / Error / Not Found / Empty / Feedback states | `apps/web/app/loading.tsx`, `app/error.tsx`, `app/not-found.tsx`, `components/feedback/empty-state.tsx`, `components/feedback/error-state.tsx` | Branded loading screen (`BrandMark` + `Loading REKA workspace` + purple progress bar); branded error boundary (`error.tsx` with `reset` retry and return link, avoids triggering string `Application error`); branded 404 (`Workspace page not found`); `EmptyState` purple icon tile with `BrandMark` fallback when no icon provided; `ErrorState` retains semantic error colors with a brand accent bar |
| Charts | `apps/web/components/charts/themed-plot.tsx`, `apps/web/lib/utils/chart-colors.ts` | Fallback hex updated from old teal `#2bb5a0` to `#8B5CF6`; Plotly charts read CSS variables from `themes.css` |
| Favicon route | `apps/web/app/favicon.ico` | Next.js file convention serves `/favicon.ico` (HTTP 200, `image/x-icon`) independent of client rendering |

---

## 6. GitHub repository Social Preview (manual owner step required)

`github/social-preview.png` (`1280x640`, `39,255` bytes) is integrated into:

1. Web Open Graph metadata (`og:image` → `/branding/social-preview.png`) and Twitter card metadata (`twitter:card = summary_large_image`), which works for any link to the running web app.
2. The release notes markdown (`docs/RELEASE_NOTES_0.2.0-alpha.1.md`).

**What cannot be done via `gh` / REST API:** GitHub's REST/GraphQL API and `gh release` do **not** expose a field to set a repository's Settings → Social preview image (the image GitHub shows when someone pastes `https://github.com/Ziad-Amr1/bim-project-intelligence` into chat/social media). The owner must upload it manually:

1. Open `https://github.com/Ziad-Amr1/bim-project-intelligence/settings` (General settings).
2. Scroll to **Social preview** → click **Edit** / **Upload an image**.
3. Select `github/social-preview.png` (1280x640, PNG) and save.

Until then, repository link unfurls on external platforms use GitHub's default auto-generated card (repository banner SVG and README social preview on web are already integrated).

---

## 7. Missing brand variants (not supplied — documented, not fabricated)

Per the strict rule **never recreate, crop, recolor, or redraw official logo artwork**, the following variants do **not** exist in the supplied brand pack. Each lists the exact official-file workaround used instead.

| Missing variant | What IS supplied | Workaround used in this integration |
|---|---|---|
| **1. Standalone Text-Only Wordmark file** (`REKA` lettering alone, without monogram pillars and without tagline) | All lockup files (`REKA-primary-dark`, `REKA-primary-light`, `REKA-monochrome-white`, `REKA-monochrome-black`) include BOTH monogram pillars and tagline (`BIM PROJECT INTELLIGENCE PLATFORM`); `REKA-monogram` has pillars ONLY (no wordmark). `bg-wordmark-integrated` is a full background artwork, not a transparent wordmark asset. | Never crop letters out of a lockup PNG/SVG. Where a compact inline wordmark is needed next to a tiny icon (top header breadcrumb), pair official `BrandMark` (`favicon-simplified.svg` icon) with **plain HTML text** `REKA` (`<span>`), which is typography, not altered logo artwork. Full lockups are used wherever a logo image is displayed. |
| **2. Separate Reversed-on-Brand-Color lockup file** (a dedicated lockup tuned for placement directly on a Primary Purple `#8B5CF6` background) | `REKA-monochrome-white` is a monochrome lockup (`#F3F1ED` on transparent) tuned for dark backgrounds (`branding/logo/dark/`); no purple-background-specific lockup variant was supplied. | For lockups in UI we place them only on their matching official surface: `REKA-primary-dark` on `#110F1C` (login brand panel, dark sidebar, launcher header/splash), `REKA-primary-light` on `#F3F1ED` (light sidebar). `REKA-monochrome-white` (`#F3F1ED` fill) can sit unmodified on **Deep Purple `#6D28D9`** (6.3:1 contrast, passes AA) but **never** on Primary Purple `#8B5CF6` for small text/tagline (`#F3F1ED` on `#8B5CF6` is 3.75:1, fails AA normal text — also the lockup's micro-tagline would be illegible). |
| **3. Light-surface-tuned standalone Monogram** (pillars-only monogram whose ribbon highlights remain visible on `#F3F1ED` / white) | `REKA-monogram` lives in `branding/logo/dark/` — its upper ribbon facets are light/off-white (`#F3F1ED` tones), which lose definition on light backgrounds. `REKA-app-icon-512` puts the monogram inside its own purple squircle tile. | For icon-only marks on light surfaces (and default `BrandMark` usage), use `REKA-app-icon-512` (purple tile provides its own guaranteed background contrast on light or dark) or `favicon-simplified` (for tiny ≤16px icons). On light sidebar masthead use full `REKA-primary-light` lockup. `BrandMark variant="monogram"` is only placed on dark tiles (`bg-[#110F1C]`). |
| **4. Sora and IBM Plex Sans font files** | Brand Identity Guidelines Board lists **Sora** (headings/display) and **IBM Plex Sans** (body) under an explicit **"Brand Suggestion"** heading. No `.ttf`, `.otf`, `.woff`, or `.woff2` font files were included in `branding/`. | Official logo lockups render text as vector outlines inside SVG (`path` geometry), so logos need **zero font files** and look identical offline. Application UI continues to use self-hosted **Inter** (UI sans), **Cairo** (Arabic), **Newsreader** (editorial), and **JetBrains Mono** (mono/IDs) — all WOFF2 files self-hosted in `apps/web/public/fonts/` under SIL OFL 1.1 for offline builds. If the owner wants Sora/IBM Plex Sans in the UI later, licensed WOFF2 files must be supplied (do not hotlink Google Fonts — offline rule). |
| **5. PNG export of `section-divider`** | `github/section-divider.svg` only (723 B). | Used as inline/referenced SVG in `README.md` and docs (crisp vector, tiny size). No raster conversion needed. |
| **6. Light-mode launcher / splash skin assets** | All launcher/splash-ready backgrounds (`bg-minimal-no-logo`, `bg-dark-architectural`, `REKA-primary-dark`) are dark-native; launcher is a dark-mode native utility. | Launcher GUI and splash intentionally use the official dark identity (`#110F1C` bg, Primary Purple accents, Deep Purple primary buttons) — matching official lockups without modification. |

---

## 8. Launcher branding and Windows executable metadata

### Runtime launcher (`launcher/reka_launcher.py`)

- Window title unchanged for compatibility: `REKA — BIM Project Intelligence Launcher`.
- Window/taskbar icon: `apply_window_brand_icon(root)` applies `reka-icon.ico` via `iconbitmap` and `icon-256.png` via `iconphoto(True, ...)` (with PhotoImage refs retained on `root` to prevent garbage collection).
- Non-blocking startup splash: `create_brand_splash(root, on_close=..., min_duration_ms=700)` creates a borderless centered `880x495` `Toplevel` titled `REKA — BIM Project Intelligence Platform` with `splash-bg-880.png`, centered `logo-primary-400.png`, tagline text, and version badge. Closes via `root.after(min_duration_ms, close)` timer (no `time.sleep` blocking Tk), click, Escape, or close button, then reveals main window (`root.deiconify()`). CLI flags `--no-splash` and `--splash-ms <ms>` exist for automated testing.
- Branded palette in `clam` ttk theme: `#110F1C` window bg, 4px `#8B5CF6` top bar, `#16122A` cards with `#2E2948` borders and `#A78BFA` card headers, `#1F183D` inputs with `#8B5CF6` focus highlight, Deep Purple `Accent.TButton` (`#6D28D9` bg, `#F3F1ED` text, `#5B21B6` hover) on **Start**, styled `TCheckbutton`, indeterminate `Horizontal.TProgressbar` (purple bar) with status label active during start/stop/restart operations, `#0E0E14` log console, and semantic status colors (`#4ADE80` ok, `#FBBF24` warning, `#F87171` error, `#A78BFA` starting). All slate/cyan hexes and codename disclaimers removed.

### Executable icon and version resources (build-time)

`scripts/build-windows-package.ps1` runs `scripts/generate_version_info.py` (uses PyInstaller's built-in `versioninfo` structures, round-trip verified via `load_version_info_from_text_file`) and passes to **both** PyInstaller builds:

- `--icon launcher\assets\reka-icon.ico`
- `--version-file dist\pyinstaller-version\reka-api-version.txt` (`FileDescription: REKA Local API Service`, `InternalName: reka-api`, `OriginalFilename: reka-api.exe`)
- `--version-file dist\pyinstaller-version\REKA-Launcher-version.txt` (`FileDescription: REKA Launcher`, `InternalName: REKA-Launcher`, `OriginalFilename: REKA-Launcher.exe`)

Shared metadata on both exes: `ProductName: REKA`, `ProductVersion: 0.2.0-alpha.1`, `FileVersion: 0.2.0-alpha.1` (numeric fixed file info `(0, 2, 0, 1)`), UTF-16LE strings with `Translation [1033, 1200]`, ASCII strings only. `CompanyName` and `LegalCopyright` are intentionally omitted rather than inventing a company name. `launcher/assets` is bundled into `REKA-Launcher.exe` via `--add-data`.

---

## 9. Portable ZIP and offline asset verification rules

Inside `REKA-Portable-0.2.0-alpha.1-win-x64.zip`, under root folder `REKA-Portable-0.2.0-alpha.1-win-x64/`:

- `web/public/branding/...` (all 20 staged brand files including `social-preview.png`) and `web/public/manifest.webmanifest` ship inside `web/` (Next standalone server serves `public/` from its working directory — `ServiceManager` runs `server.js` with cwd = staged `web/`). `build-windows-package.ps1` also copies `.next/static` and `public` into staged `web/` (verified during packaging).
- `web/.next/server/app/favicon.ico` (or route manifest for `/favicon.ico` generated from `apps/web/app/favicon.ico`) serves `/favicon.ico` via the Next server.
- `assets/` (all 8 launcher derivative files) sits beside `REKA-Launcher.exe` and is also embedded inside the exe.
- `github/README-banner.svg`, `github/README-banner.png`, `github/section-divider.svg`, and `docs/images/*.png` (+ GIF/MP4) are staged so README images render offline from extracted `README.md` (GitHub raw links are not needed).
- Files that live **inside** the zip never contain the zip's SHA-256 (would be a circular hash). Zip size and SHA-256 are reported only in non-staged release notes / QA report / GitHub release body.

---

## 10. Legal & trademark status

- **Brand usage:** REKA is the official product brand supplied by the project owner; the brand kit is now used in the product UI, launcher, packaging, and documentation.
- **Trademark status (accurate legal note, not a UI codename disclaimer):** REKA is **not a registered or trademark-cleared trademark**. Preliminary searches surfaced existing software uses including **Reka UI** (`reka-ui.com`) and **REKA App Builder**. Formal clearance in relevant trademark classes (software/SaaS and construction technology), domain clearance, and owner legal review are required **before commercial adoption**. See `docs/PRODUCT_IDENTITY.md`.
- Original brand boards and logo files remain the property of their owner; Apache-2.0 licensing of source code does not grant third-party trademark rights in third-party names (standard Apache-2.0 Section 6 trademark scope).
