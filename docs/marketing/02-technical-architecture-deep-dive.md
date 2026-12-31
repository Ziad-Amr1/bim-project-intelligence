# Draft 2 — Technical Architecture Deep Dive

**Channel suggestion:** dev.to, Hashnode, engineering blog, GitHub Discussions.
**Audience:** backend/BIM developers interested in IFC parsing, Clean Architecture, and reliability engineering.

---

<p align="center">
  <img src="../../github/technical-header.svg" alt="REKA technical deep dive" width="1280" height="160" />
</p>

## Title

What a technical audit of an IFC ingestion platform actually found: idempotency, orphan files, symlink traps, and 834 MB of RAM

Over the last few weeks I ran a structured technical audit on my open-source BIM platform (**REKA**, repo `bim-project-intelligence`), then turned the results into an installer-free Windows release. Here are the concrete engineering problems the audit surfaced, how we fixed them, and what's still unsolved.

Repo: https://github.com/Ziad-Amr1/bim-project-intelligence

### 1. Clean Architecture that tests enforce, not just diagrams claim

The backend core (`src/reka_core`) is split into `domain`, `application`, and `infrastructure` layers, wired by a single `AppContainer` used by both FastAPI (`apps/api`) and the background worker (`apps/worker`).

AST-based tests walk every module under `domain/` and `application/` and fail if any file imports `fastapi`, `sqlalchemy`, `redis`, `ifcopenshell`, or `reka_core.infrastructure`. That catches accidental coupling in PRs long before someone notices domain rules living inside an HTTP route.

### 2. IFC quantities and traceability: don't invent what the file doesn't say

Early versions of many IFC tools blur two different things: IFC Base Quantities (`IfcElementQuantity` / `Qto_*` sets) and geometrically computed quantities. In this codebase, quantities come from `Qto_*` sets and are normalized to SI (`m`, `m2`, `m3`) with `qset_name` and source-type provenance.

Benchmark on a real 115 MB IFC2x3 export (15,598 elements, length unit mm → scaled by `0.001`):
- 15,598 / 15,598 elements extracted with matching GlobalIds, 0 fabricated GlobalIds.
- 15,294 / 15,294 material assignments and storey levels on all 15,598 elements.
- 88,269 properties matched reference extraction (`should_inherit=True`) with 0 value/unit mismatches.
- **0 IFC Base Quantities in the file** — because Revit exported it without Base Quantities enabled. So quantity takeoff for that model is legitimately empty, and the `QTO-MISSING-QUANTITIES` quality rule flags all 15,598 elements instead of returning fake zeros.

### 3. Idempotent uploads are harder than "hash the file and check"

The audit tested concurrent uploads and retries against real SQLAlchemy transactions. Fixes that landed:

- **Idempotency scoped per model, not global:** unique constraint on `(model_id, idempotency_key)`, plus a non-unique standalone index for lookup efficiency. Replaying the same key with the same SHA-256 content returns the existing version and never enqueues a second job. Reusing the key for *different* content raises a domain `DomainConflictError` mapped to **HTTP 409**.
- **Orphan storage files on retry:** a generic `IntegrityError` retry loop used to catch the "different content for same key" conflict and retry writing another copy to disk. Retries now only wrap repository insert conflicts, and `DomainConflictError` is raised cleanly before storage write when an idempotency key collision on content is detected upfront.
- **Orphan database rows on bad input:** string lengths for labels, schema, discipline, and export configuration are validated *upfront* before `Model` creation is committed, so a rejected upload doesn't leave an empty model row behind.
- **Queue failure handling:** if enqueuing fails after commit, the version is marked `FAILED` with a clear reason rather than staying `QUEUED` forever.
- **GlobalId integrity:** versions missing GlobalIds or with duplicate GlobalIds fail atomically with `processing_error` recorded, never silently patched with synthetic IDs. Quality checks only run after successful processing, and `processing_warnings` are persisted and surfaced in API responses.

### 4. File storage: the unanchored `.gitignore` bug that hid source code

One of the highest-impact bugs wasn't in Python logic at all — it was in `.gitignore`.

Two unanchored rules (`lib/` and `storage/`) matched **source directories** anywhere in the tree:
- `apps/web/lib/api/` and `apps/web/lib/store/` were never committed. The project built on the author's machine and failed on a clean clone.
- `src/reka_core/infrastructure/storage/` itself was untracked and ignored!

Anchoring them (`/lib/`, `/storage/`) exposed the missing source immediately. Clean-clone builds and CI now protect against regressions.

On the storage implementation itself (`LocalFileStorage`):
- `save()` normalizes keys to portable relative paths and rejects absolute paths, drive letters, UNC prefixes, `..` segments, NUL/control characters, and symlinked path components.
- Containment is verified with `Path.resolve()` against `base_dir`. Reads also accept legacy absolute URIs *only* if they resolve inside `base_dir`.
- Writes use `tempfile.mkstemp` in the target directory + `flush()` + `fsync()` + `os.replace()`, with temp-file cleanup on exceptions. 19 dedicated tests cover traversal, symlink escape, overwrite atomicity, and legacy URI containment.

### 5. Packaging a Python + Next.js app so testers don't need Python or Node

The portable Windows zip bundles:
- A PyInstaller `reka-api.exe` (bundled Python, FastAPI, SQLAlchemy, IfcOpenShell native binaries).
- A PyInstaller windowed `REKA-Launcher.exe` (Tkinter GUI + CLI, stdlib only).
- The official `node.exe` plus Next.js standalone `server.js`.

Two Windows-specific pitfalls showed up while testing the extracted zip on an isolated directory:
1. **Next standalone symlinks on Windows:** Next's tracer created symlinks pointing into `node_modules/.pnpm` without the directory flag, so `listdir()` failed with access-denied/ENOTDIR even though `readlink()` worked. And junctions contain absolute paths that cannot be baked into a distributable zip.
   **Fix:** the build stages real `.pnpm` directories plus a relative `node_modules-links.json` manifest, and the launcher creates **directory junctions locally on the target machine at startup** (`mklink /J` needs no admin rights). That preserves Node's realpath peer-dependency resolution (`styled-jsx`, `react`) on any extraction path.
2. **`pydantic-settings` complex decoding:** `REKA_CORS_ORIGINS="http://localhost:3001,http://localhost:3000"` crashed startup because `pydantic-settings` calls `json.loads` on `list` fields *before* `@field_validator(mode="before")` runs. Adding `NoDecode` let the validator parse both comma-separated and JSON-array strings.

### What's still unsolved (honest list)

- Upload bytes are bounded at the HTTP boundary (HTTP 413) but still buffered in memory before hashing and saving; streaming directly to storage is next.
- Peak parse memory was ~834 MB for a 115 MB IFC2x3 file; concurrent-parse memory pressure is not yet benchmarked safely.
- Worker jobs stuck in `PROCESSING` after a worker crash aren't reclaimed by lease timeout yet (though DB `QUEUED` sweep handles queued backlog).
- IFC OpenShell's `networkx`-dependent modules emit a harmless build-time note; full geometry mesh export isn't part of the MVP scope.

If any of these overlap with problems you've solved in open BIM pipelines, issues and PRs are open: https://github.com/Ziad-Amr1/bim-project-intelligence
