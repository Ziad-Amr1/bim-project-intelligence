<#
.SYNOPSIS
    Builds self-contained Windows executables and a portable REKA zip.

.DESCRIPTION
    - Builds reka-api.exe (PyInstaller, includes IfcOpenShell and reka_core).
    - Builds REKA-Launcher.exe (PyInstaller windowed GUI + CLI).
    - Builds Next.js standalone output with NEXT_PUBLIC_API_URL set to the portable origin.
    - Stages REKA-Portable-<Version>-win-x64 with node.exe, web/server.js, binaries, and docs.
    - Emits SHA-256 checksums for all payload files and the final zip.

    Build-only dependencies: PyInstaller installed into .venv, Node + pnpm for apps/web.
    Built artifacts are written to dist/ (gitignored).
#>
param(
    [string]$Version = "0.2.0-alpha.1",
    [string]$ApiOrigin = "http://127.0.0.1:8000",
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

$Python = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    throw "Expected virtual environment Python at $Python. Create .venv and run pip install -e .[dev] pyinstaller first."
}

$PkgName = "REKA-Portable-$Version-win-x64"
$DistRoot = Join-Path $RepoRoot "dist"
$StageDir = Join-Path $DistRoot $PkgName
$PyWork = Join-Path $DistRoot "pyinstaller-work"
$PySpec = Join-Path $DistRoot "pyinstaller-spec"
$PyVerDir = Join-Path $DistRoot "pyinstaller-version"
$BrandIcon = Join-Path $RepoRoot "launcher\assets\reka-icon.ico"
$BrandAssetsDir = Join-Path $RepoRoot "launcher\assets"

if (-not (Test-Path $BrandIcon)) {
    throw "Brand icon not found at $BrandIcon. Run python scripts/prepare_brand_assets.py first."
}

if (-not $SkipBuild) {
    & $Python -m PyInstaller --version | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller is not installed in .venv. Run: .\.venv\Scripts\python.exe -m pip install pyinstaller"
    }

    & $Python (Join-Path $PSScriptRoot "generate_version_info.py") --version $Version --out-dir $PyVerDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to generate Windows version resources" }

    Write-Host "==> Building reka-api.exe" -ForegroundColor Cyan
    $pyiCommon = @("--noconfirm", "--clean", "--onefile", "--distpath", (Join-Path $DistRoot "bin"), "--workpath", $PyWork, "--specpath", $PySpec)

    & $Python -m PyInstaller @pyiCommon `
        --name "reka-api" `
        --icon $BrandIcon `
        --version-file (Join-Path $PyVerDir "reka-api-version.txt") `
        --paths (Join-Path $RepoRoot "apps\api") `
        --paths (Join-Path $RepoRoot "src") `
        --collect-all ifcopenshell `
        --collect-submodules uvicorn `
        --collect-submodules reka_core `
        --collect-submodules app `
        --exclude-module pytest `
        (Join-Path $RepoRoot "launcher\api_entry.py")
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed for reka-api" }

    Write-Host "==> Building REKA-Launcher.exe" -ForegroundColor Cyan
    & $Python -m PyInstaller @pyiCommon `
        --name "REKA-Launcher" `
        --windowed `
        --icon $BrandIcon `
        --version-file (Join-Path $PyVerDir "REKA-Launcher-version.txt") `
        --add-data "${BrandAssetsDir};assets" `
        (Join-Path $RepoRoot "launcher\reka_launcher.py")
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed for REKA-Launcher" }

    Write-Host "==> Building Next.js standalone web (NEXT_PUBLIC_API_URL=$ApiOrigin)" -ForegroundColor Cyan
    Push-Location (Join-Path $RepoRoot "apps\web")
    try {
        $env:NEXT_PUBLIC_API_URL = $ApiOrigin
        $env:NEXT_TELEMETRY_DISABLED = "1"
        $env:CI = "true"
        $pnpmCmd = Get-Command pnpm.cmd -ErrorAction SilentlyContinue
        if ($null -ne $pnpmCmd) {
            & $pnpmCmd.Source run build
        } else {
            & pnpm run build
        }
        if ($LASTEXITCODE -ne 0) { throw "Next.js production build failed" }
    } finally {
        Pop-Location
        Remove-Item Env:NEXT_PUBLIC_API_URL -ErrorAction SilentlyContinue
    }
}

& $Python (Join-Path $PSScriptRoot "stage_portable.py") --repo-root $RepoRoot --stage-dir $StageDir --version $Version
if ($LASTEXITCODE -ne 0) { throw "Failed to stage portable directory" }

Write-Host "==> Generating checksums and zip" -ForegroundColor Cyan
& $Python (Join-Path $PSScriptRoot "make_release_zip.py") --stage-dir $StageDir --out-dir $DistRoot
if ($LASTEXITCODE -ne 0) { throw "Failed to create release zip" }

Write-Host "Done: $(Join-Path $DistRoot "$PkgName.zip")" -ForegroundColor Green
