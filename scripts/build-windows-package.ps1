<#
.SYNOPSIS
    Builds and deploys REKA on Windows in Incremental (default) or Release mode.

.DESCRIPTION
    Mode = Incremental (DEFAULT):
      - Detects changed files using the component dependency graph.
      - Rebuilds ONLY affected components while reusing PyInstaller and Next.js caches.
      - Deploys ONLY changed/added/deleted files directly into -DeployDir (default: E:\REKA-Testing)
        with automatic SHA-256 verification and transactional rollback.
      - Performs a fast no-op if nothing relevant changed.
      - Does NOT build a full Portable ZIP or silently escalate to Release mode.

    Mode = Release (EXPLICIT):
      - Performs a full production build of all components.
      - Stages dist\REKA-Portable-<Version>-win-x64 and generates the full ZIP + SHA256SUMS.txt.
      - Optionally generates an incremental update patch when -BaseDir and -FromVersion are supplied.

.EXAMPLE
    # Default fast incremental dev build + deploy into E:\REKA-Testing
    .\scripts\build-windows-package.ps1

.EXAMPLE
    # Explicit full production release build + incremental patch
    .\scripts\build-windows-package.ps1 -Mode Release -Version 0.3.1 -BaseDir dist\REKA-Portable-0.3.0-win-x64 -FromVersion 0.3.0
#>
param(
    [ValidateSet("Incremental", "Release")]
    [string]$Mode = "Incremental",
    [string]$Version = "0.3.1",
    [string]$ApiOrigin = "http://127.0.0.1:8000",
    [string]$DeployDir = "E:\REKA-Testing",
    [string]$BaseDir = "",
    [string]$FromVersion = "",
    [string[]]$ForceComponents = @(),
    [switch]$CleanCache,
    [switch]$DryRun,
    [switch]$NoDeploy,
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

$Python = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    throw "Expected virtual environment Python at $Python. Create .venv and run pip install -e .[dev] pyinstaller first."
}

# ── MODE A: INCREMENTAL DEVELOPMENT BUILD (DEFAULT) ────────────────────────────
if ($Mode -eq "Incremental") {
    $incArgs = @(
        (Join-Path $PSScriptRoot "incremental_build.py"),
        "--version", $Version,
        "--target-dir", $DeployDir,
        "--api-origin", $ApiOrigin
    )
    if ($ForceComponents.Count -gt 0) {
        $incArgs += "--force"
        $incArgs += $ForceComponents
    }
    if ($DryRun) { $incArgs += "--dry-run" }
    if ($NoDeploy) { $incArgs += "--no-deploy" }

    & $Python @incArgs
    if ($LASTEXITCODE -ne 0) { throw "Incremental build/deploy failed (exit $LASTEXITCODE)" }
    exit 0
}

# ── MODE B: EXPLICIT FULL PRODUCTION RELEASE ──────────────────────────────────
Write-Host "==> Running EXPLICIT Full Production Release build (v$Version)" -ForegroundColor Magenta

$PkgName = "REKA-Portable-$Version-win-x64"
$DistRoot = Join-Path $RepoRoot "dist"
$CacheRoot = Join-Path $RepoRoot ".build-cache"
$StageDir = Join-Path $DistRoot $PkgName
$PyWorkApi = Join-Path $CacheRoot "pyinstaller-api-work"
$PyWorkLauncher = Join-Path $CacheRoot "pyinstaller-launcher-work"
$PySpec = Join-Path $CacheRoot "pyinstaller-spec"
$PyVerDir = Join-Path $CacheRoot "pyinstaller-version"
$BrandIcon = Join-Path $RepoRoot "launcher\assets\reka-icon.ico"
$BrandAssetsDir = Join-Path $RepoRoot "launcher\assets"
$ErrorCatalogFile = Join-Path $RepoRoot "shared\diagnostics\error-catalog.json"
$LauncherManifest = Join-Path $RepoRoot "scripts\reka-launcher.manifest"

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

    $cleanFlag = @()
    if ($CleanCache) { $cleanFlag = @("--clean") }

    Write-Host "==> Building reka-api.exe" -ForegroundColor Cyan
    & $Python -m PyInstaller --noconfirm @cleanFlag --onefile `
        --distpath (Join-Path $DistRoot "bin") `
        --workpath $PyWorkApi `
        --specpath $PySpec `
        --name "reka-api" `
        --icon $BrandIcon `
        --version-file (Join-Path $PyVerDir "reka-api-version.txt") `
        --paths (Join-Path $RepoRoot "apps\api") `
        --paths (Join-Path $RepoRoot "src") `
        --add-data "${ErrorCatalogFile};diagnostics" `
        --collect-all ifcopenshell `
        --collect-submodules uvicorn `
        --collect-submodules reka_core `
        --collect-submodules app `
        --exclude-module pytest `
        (Join-Path $RepoRoot "launcher\api_entry.py")
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed for reka-api" }

    Write-Host "==> Building REKA-Launcher.exe" -ForegroundColor Cyan
    & $Python -m PyInstaller --noconfirm @cleanFlag --onefile `
        --distpath (Join-Path $DistRoot "bin") `
        --workpath $PyWorkLauncher `
        --specpath $PySpec `
        --name "REKA-Launcher" `
        --windowed `
        --icon $BrandIcon `
        --manifest $LauncherManifest `
        --version-file (Join-Path $PyVerDir "REKA-Launcher-version.txt") `
        --paths (Join-Path $RepoRoot "launcher") `
        --paths (Join-Path $RepoRoot "src") `
        --add-data "${BrandAssetsDir};assets" `
        --add-data "${ErrorCatalogFile};diagnostics" `
        --collect-submodules reka_core.diagnostics `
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

if ($BaseDir -and $FromVersion) {
    Write-Host "==> Generating incremental update patch ($FromVersion -> $Version)" -ForegroundColor Cyan
    & $Python (Join-Path $PSScriptRoot "build-update-patch.py") `
        --base-dir $BaseDir `
        --target-dir $StageDir `
        --from-version $FromVersion `
        --to-version $Version `
        --out-dir $DistRoot `
        --full-zip (Join-Path $DistRoot "$PkgName.zip")
    if ($LASTEXITCODE -ne 0) { throw "Failed to build incremental update patch" }
}

Write-Host "Release complete: $(Join-Path $DistRoot "$PkgName.zip")" -ForegroundColor Green
