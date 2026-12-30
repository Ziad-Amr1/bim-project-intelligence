# Shared Contracts

Versioned integration contracts shared between `apps/api`, `apps/worker`, `apps/web`, and external integrations such as RevitAI Studio.

- `v1/ifc-submission.schema.json` — multipart metadata contract for IFC ingestion uploads (`POST /api/v1/projects/{project_id}/models`).
- `v1/model-version-event.schema.json` — lifecycle status payload (`queued` -> `processing` -> `processed` | `failed`) shared by API and background workers.

FastAPI also publishes live OpenAPI 3.1 schemas at `/openapi.json` for the running `api/v1` surface. Breaking changes require a new contract version directory (`v2/`).
