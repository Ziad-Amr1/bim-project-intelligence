"""Generate PyInstaller Windows version-resource files for REKA executables.

Uses PyInstaller's built-in versioninfo structures (no extra dependency) and verifies
each file round-trips through PyInstaller's own loader before writing is reported OK.
CompanyName and LegalCopyright are intentionally omitted rather than invented.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from PyInstaller.utils.win32 import versioninfo
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VSVersionInfo,
    VarFileInfo,
    VarStruct,
)


def version_tuple(version: str) -> tuple[int, int, int, int]:
    nums = [int(n) for n in re.findall(r"\d+", version)][:4]
    while len(nums) < 4:
        nums.append(0)
    return (nums[0], nums[1], nums[2], nums[3])


def build_structure(
    version: str,
    *,
    description: str,
    internal_name: str,
    original_filename: str,
) -> VSVersionInfo:
    vt = version_tuple(version)
    strings = [
        StringStruct("Comments", "REKA - BIM Project Intelligence Platform (local alpha pre-release)"),
        StringStruct("FileDescription", description),
        StringStruct("FileVersion", version),
        StringStruct("InternalName", internal_name),
        StringStruct("OriginalFilename", original_filename),
        StringStruct("ProductName", "REKA"),
        StringStruct("ProductVersion", version),
    ]
    return VSVersionInfo(
        ffi=FixedFileInfo(
            filevers=vt,
            prodvers=vt,
            mask=0x3F,
            flags=0x0,
            OS=0x40004,
            fileType=0x1,
            subtype=0x0,
            date=(0, 0),
        ),
        kids=[
            StringFileInfo([StringTable("040904B0", strings)]),
            VarFileInfo([VarStruct("Translation", [1033, 1200])]),
        ],
    )


def write_and_verify(path: Path, vs: VSVersionInfo) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(str(vs) + "\n", encoding="utf-8")
    loaded = versioninfo.load_version_info_from_text_file(str(path))
    assert loaded == vs, f"Round-trip mismatch for {path}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="0.2.0-alpha.1")
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    api_path = out_dir / "reka-api-version.txt"
    launcher_path = out_dir / "REKA-Launcher-version.txt"
    write_and_verify(
        api_path,
        build_structure(
            args.version,
            description="REKA Local API Service",
            internal_name="reka-api",
            original_filename="reka-api.exe",
        ),
    )
    write_and_verify(
        launcher_path,
        build_structure(
            args.version,
            description="REKA Launcher",
            internal_name="REKA-Launcher",
            original_filename="REKA-Launcher.exe",
        ),
    )
    print(f"Version resources verified: {api_path}, {launcher_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
