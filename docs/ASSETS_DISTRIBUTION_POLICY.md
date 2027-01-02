# REKA Portable Assets Inventory & Distribution Policy

This document inventories every static and runtime asset distributed inside the REKA Windows Portable package (`assets/`, `github/`, `web/public/`) and defines the distribution and security policy for each category.

---

## 1. Asset Classification & Inventory

### A. Portable `assets/` Directory (8 files)

| File | Size | Type | Classification | Distribution Policy |
|---|---|---|---|---|
| `assets/reka-icon.ico` | 15.8 KB | Multi-res Windows icon (16–256px) | Public static UI resource | Embedded into `REKA-Launcher.exe` & `reka-api.exe` **and** shipped in `assets/` for runtime Tk window/dialog branding |
| `assets/icon-64.png` | 2.6 KB | App icon bitmap (64×64) | Public static UI resource | Bundled into `REKA-Launcher.exe` (`_MEIPASS/assets`) and shipped in `assets/` |
| `assets/icon-256.png` | 10.6 KB | App icon bitmap (256×256) | Public static UI resource | Bundled into `REKA-Launcher.exe` and shipped in `assets/` |
| `assets/logo-header-320.png` | 12.1 KB | Header lockup (320px) | Public static UI resource | Bundled into `REKA-Launcher.exe` and shipped in `assets/` |
| `assets/logo-monochrome-white-480.png` | 11.4 KB | Monochrome white wordmark | Public static UI resource | Bundled into `REKA-Launcher.exe` and shipped in `assets/` |
| `assets/logo-primary-400.png` | 14.3 KB | Primary brand lockup (400px) | Public static UI resource | Bundled into `REKA-Launcher.exe` and shipped in `assets/` |
| `assets/logo-primary-600.png` | 22.9 KB | Primary brand lockup (600px) | Public static UI resource | Bundled into `REKA-Launcher.exe` and shipped in `assets/` |
| `assets/splash-bg-880.png` | 11.2 KB | Splash screen background | Public static UI resource | Bundled into `REKA-Launcher.exe` and shipped in `assets/` |

### B. Source Brand Kit (`branding/`) & Repository Banners (`github/`)

| Path | Count | Classification | Distribution Policy |
|---|---|---|---|
| `branding/logo/{dark,light}/*.{svg,png}` | 12 files | Public static brand master assets | Kept in repo; rasterized derivatives generated via `scripts/prepare_brand_assets.py` |
| `branding/icons/{app,favicon}/*.{svg,png,ico}` | 7 files | Public static brand icons | Favicons copied into `apps/web/public/` |
| `branding/backgrounds/*.{svg,png}` | 10 files | Public static UI backgrounds | Used for documentation and splash generation |
| `github/README-banner.{svg,png}`, `section-divider.svg` | 3 files | Public documentation graphics | Shipped in Portable `github/` so offline `README.md` renders cleanly |

### C. Runtime & Diagnostic Resources

| Resource | Location | Classification | Distribution Policy |
|---|---|---|---|
| `shared/diagnostics/error-catalog.json` | Bundled in EXEs (`diagnostics/`) + Next.js bundle | Application runtime resource | Single source of truth; bundled cleanly inside PyInstaller EXEs and Next.js build |
| `node/node.exe` | Portable `node/` | Licensed third-party runtime (MIT) | Shipped unmodified alongside `LICENSE`; reused across incremental builds |
| System UI & monospace fonts (`Segoe UI`, `Cascadia Mono`, `Consolas`) | OS-provided | Licensed third-party (Windows OS) | Referenced at runtime via OS font APIs — never redistributed |

### D. Secrets & Credentials

| Category | Present in Portable Package? | Policy |
|---|---|---|
| API keys, passwords, private signing keys, session tokens, `.env` secrets | **NONE (0 files)** | Strictly forbidden in Portable packages, build caches, and diagnostic reports. Ed25519 release signing keys exist only in CI/release environments (`--sign-key-b64`), never shipped in client builds. |

---

## 2. Security & Obfuscation Policy

1. **No fake encryption / security theater:** Public logos, icons, and documentation graphics remain ordinary accessible files. We do **not** encrypt public UI images or embed decryption keys inside the executable.
2. **Integrity over secrecy:** All shipped assets are covered by `SHA256SUMS.txt` (in Release mode) and `deployment-manifest.json` (in Incremental mode) so tampering or corruption is detected immediately.
3. **License compliance:** Third-party runtimes (`node.exe`, `IfcOpenShell`, Python stdlib/packages) are distributed in compliance with their respective open-source licenses; Windows system fonts are never copied or bundled.
4. **Future confidential resources:** If a future feature requires genuinely confidential material (such as a paid license key or cloud credential), it must be stored in OS-protected per-user storage (Windows Credential Manager / DPAPI) or validated server-side—never hidden inside `assets/`.
