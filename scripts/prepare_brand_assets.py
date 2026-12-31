"""Stage official REKA brand asset copies for web and launcher from the supplied originals.

Never modifies the source files in branding/ or github/.
Web copies are byte-identical. Launcher copies are proportionally scaled only (LANCZOS),
with no recoloring, cropping, or logo redraw. The generated launcher PNG/ICO outputs are
committed so normal builds do not need Pillow; only regenerating them does.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

WEB_FILES = [
    ("branding/logo/dark/REKA-primary-dark.svg", "branding/logo/REKA-primary-dark.svg"),
    ("branding/logo/dark/REKA-primary-dark.png", "branding/logo/REKA-primary-dark.png"),
    ("branding/logo/light/REKA-primary-light.svg", "branding/logo/REKA-primary-light.svg"),
    ("branding/logo/light/REKA-primary-light.png", "branding/logo/REKA-primary-light.png"),
    ("branding/logo/dark/REKA-monochrome-white.svg", "branding/logo/REKA-monochrome-white.svg"),
    ("branding/logo/light/REKA-monochrome-black.svg", "branding/logo/REKA-monochrome-black.svg"),
    ("branding/logo/dark/REKA-monogram.svg", "branding/logo/REKA-monogram.svg"),
    ("branding/icons/app/REKA-app-icon-512.svg", "branding/icons/REKA-app-icon-512.svg"),
    ("branding/icons/app/REKA-app-icon-512.png", "branding/icons/REKA-app-icon-512.png"),
    ("branding/icons/favicon/favicon-simplified.svg", "branding/icons/favicon-simplified.svg"),
    ("branding/icons/favicon/favicon-16x16.png", "branding/icons/favicon-16x16.png"),
    ("branding/icons/favicon/favicon-32x32.png", "branding/icons/favicon-32x32.png"),
    ("branding/icons/favicon/apple-touch-icon.png", "branding/icons/apple-touch-icon.png"),
    ("branding/icons/favicon/favicon.ico", "branding/icons/favicon.ico"),
    ("branding/backgrounds/bg-dark-architectural.svg", "branding/backgrounds/bg-dark-architectural.svg"),
    ("branding/backgrounds/bg-light-architectural.svg", "branding/backgrounds/bg-light-architectural.svg"),
    ("branding/backgrounds/bg-minimal-no-logo.svg", "branding/backgrounds/bg-minimal-no-logo.svg"),
    ("branding/backgrounds/bg-purple-geometric.svg", "branding/backgrounds/bg-purple-geometric.svg"),
    ("branding/backgrounds/bg-wordmark-integrated.svg", "branding/backgrounds/bg-wordmark-integrated.svg"),
    ("github/social-preview.png", "branding/social-preview.png"),
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage_web_assets() -> None:
    public_dir = REPO_ROOT / "apps" / "web" / "public"
    for rel_src, rel_dst in WEB_FILES:
        src = REPO_ROOT / rel_src
        dst = public_dir / rel_dst
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        if sha256(src) != sha256(dst):
            raise RuntimeError(f"Copy checksum mismatch: {src} -> {dst}")
    shutil.copy2(
        REPO_ROOT / "branding" / "icons" / "favicon" / "favicon.ico",
        REPO_ROOT / "apps" / "web" / "app" / "favicon.ico",
    )
    print(f"Copied {len(WEB_FILES)} byte-identical web brand assets plus app/favicon.ico")


def stage_launcher_assets() -> None:
    try:
        from PIL import Image
    except ImportError as exc:
        raise SystemExit(
            "Pillow is only required to regenerate launcher PNG/ICO derivatives. "
            "Generated files are committed in launcher/assets; install Pillow into a temporary "
            "environment to regenerate rather than adding it as an app dependency."
        ) from exc

    out = REPO_ROOT / "launcher" / "assets"
    out.mkdir(parents=True, exist_ok=True)
    resample = Image.Resampling.LANCZOS

    app_icon = Image.open(REPO_ROOT / "branding" / "icons" / "app" / "REKA-app-icon-512.png").convert("RGBA")
    app_icon.resize((256, 256), resample).save(out / "icon-256.png", format="PNG", optimize=True)
    app_icon.resize((64, 64), resample).save(out / "icon-64.png", format="PNG", optimize=True)
    app_icon.save(
        out / "reka-icon.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    primary_dark = Image.open(REPO_ROOT / "branding" / "logo" / "dark" / "REKA-primary-dark.png").convert("RGB")
    primary_dark.resize((320, 128), resample).save(out / "logo-header-320.png", format="PNG", optimize=True)
    primary_dark.resize((400, 160), resample).save(out / "logo-primary-400.png", format="PNG", optimize=True)
    primary_dark.resize((600, 240), resample).save(out / "logo-primary-600.png", format="PNG", optimize=True)

    mono_white = Image.open(REPO_ROOT / "branding" / "logo" / "dark" / "REKA-monochrome-white.png").convert("RGBA")
    mono_white.resize((480, 192), resample).save(out / "logo-monochrome-white-480.png", format="PNG", optimize=True)

    splash_bg = Image.open(REPO_ROOT / "branding" / "backgrounds" / "bg-minimal-no-logo.png").convert("RGB")
    splash_bg.resize((880, 495), resample).save(out / "splash-bg-880.png", format="PNG", optimize=True)

    ico_check = Image.open(out / "reka-icon.ico")
    print(f"Generated launcher assets in {out}; ICO sizes={sorted(ico_check.ico.sizes())}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web-only", action="store_true", help="Only copy web assets (no Pillow needed)")
    args = parser.parse_args()
    stage_web_assets()
    if not args.web_only:
        stage_launcher_assets()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
