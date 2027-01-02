import copy
from uuid import UUID

from reka_core.domain.elements.entities import Element
from reka_core.domain.exceptions import DomainConflictError
from reka_core.domain.models.entities import Model, ModelVersion, ModelVersionStatus
from reka_core.domain.models.findings import FindingSeverity, QualityFinding
from reka_core.domain.projects.entities import Project
from reka_core.domain.quantities.entities import Quantity, QuantityKind


def _initial_data() -> dict:
    return {
        "projects": {},
        "models": {},
        "versions": {},
        "elements": {},
        "quantities": {},
        "findings": {},
    }


class InMemoryStore:
    def __init__(self) -> None:
        self.data: dict = _initial_data()


class _ProjectRepo:
    def __init__(self, data: dict) -> None:
        self._data = data

    def add(self, project: Project) -> None:
        if project.code is not None and any(
            p.id != project.id and p.code == project.code for p in self._data["projects"].values()
        ):
            raise DomainConflictError(f"Project code '{project.code}' already exists")
        self._data["projects"][project.id] = copy.deepcopy(project)

    def get(self, project_id: UUID) -> Project | None:
        found = self._data["projects"].get(project_id)
        return copy.deepcopy(found) if found else None

    def list_all(self) -> list[Project]:
        items = sorted(self._data["projects"].values(), key=lambda p: p.created_at, reverse=True)
        return copy.deepcopy(items)

    def get_by_code(self, code: str) -> Project | None:
        for project in self._data["projects"].values():
            if project.code is not None and project.code == code:
                return copy.deepcopy(project)
        return None

    def delete(self, project_id: UUID) -> bool:
        if project_id not in self._data["projects"]:
            return False
        model_ids = [
            m.id for m in self._data["models"].values() if m.project_id == project_id
        ]
        version_ids = [
            v.id for v in self._data["versions"].values() if v.model_id in model_ids
        ]
        for vid in version_ids:
            self._data["elements"].pop(vid, None)
            self._data["quantities"].pop(vid, None)
            self._data["findings"].pop(vid, None)
            self._data["versions"].pop(vid, None)
        for mid in model_ids:
            self._data["models"].pop(mid, None)
        self._data["projects"].pop(project_id, None)
        return True


class _ModelRepo:
    def __init__(self, data: dict) -> None:
        self._data = data

    def add_model(self, model: Model) -> None:
        if any(
            m.id != model.id
            and m.project_id == model.project_id
            and m.source_model_identifier == model.source_model_identifier
            for m in self._data["models"].values()
        ):
            raise DomainConflictError(
                f"Model with source_model_identifier '{model.source_model_identifier}' already exists in project"
            )
        self._data["models"][model.id] = copy.deepcopy(model)

    def get_model(self, model_id: UUID) -> Model | None:
        found = self._data["models"].get(model_id)
        return copy.deepcopy(found) if found else None

    def find_model_by_identifier(self, project_id: UUID, source_model_identifier: str) -> Model | None:
        for model in self._data["models"].values():
            if model.project_id == project_id and model.source_model_identifier == source_model_identifier:
                return copy.deepcopy(model)
        return None

    def list_models(self, project_id: UUID | None = None) -> list[Model]:
        models = list(self._data["models"].values())
        if project_id is not None:
            models = [m for m in models if m.project_id == project_id]
        return copy.deepcopy(models)

    def add_version(self, version: ModelVersion) -> None:
        if any(
            v.id != version.id
            and v.model_id == version.model_id
            and v.idempotency_key == version.idempotency_key
            for v in self._data["versions"].values()
        ):
            raise DomainConflictError(
                f"idempotency_key '{version.idempotency_key}' already exists for this model"
            )
        self._data["versions"][version.id] = copy.deepcopy(version)

    def update_version(self, version: ModelVersion) -> None:
        self._data["versions"][version.id] = copy.deepcopy(version)

    def get_version(self, version_id: UUID) -> ModelVersion | None:
        found = self._data["versions"].get(version_id)
        return copy.deepcopy(found) if found else None

    def find_version_by_idempotency_key(
        self,
        idempotency_key: str,
        model_id: UUID | None = None,
    ) -> ModelVersion | None:
        matches = [
            v
            for v in self._data["versions"].values()
            if v.idempotency_key == idempotency_key and (model_id is None or v.model_id == model_id)
        ]
        if not matches:
            return None
        matches.sort(key=lambda v: v.uploaded_at)
        return copy.deepcopy(matches[0])

    def list_versions(
        self,
        model_id: UUID | None = None,
        project_id: UUID | None = None,
    ) -> list[ModelVersion]:
        versions = list(self._data["versions"].values())
        if model_id is not None:
            versions = [v for v in versions if v.model_id == model_id]
        if project_id is not None:
            model_ids = {m.id for m in self._data["models"].values() if m.project_id == project_id}
            versions = [v for v in versions if v.model_id in model_ids]
        versions.sort(key=lambda v: v.uploaded_at, reverse=True)
        return copy.deepcopy(versions)

    def list_versions_by_status(self, status: ModelVersionStatus) -> list[ModelVersion]:
        versions = [v for v in self._data["versions"].values() if v.status == status]
        versions.sort(key=lambda v: v.uploaded_at)
        return copy.deepcopy(versions)


class _ElementRepo:
    def __init__(self, data: dict) -> None:
        self._data = data

    def replace_for_version(self, model_version_id: UUID, elements: list[Element]) -> None:
        if len({e.global_id for e in elements}) != len(elements):
            raise DomainConflictError("Duplicate global_id values within model version")
        self._data["elements"][model_version_id] = copy.deepcopy(elements)

    def list_by_version(self, model_version_id: UUID) -> list[Element]:
        return copy.deepcopy(self._data["elements"].get(model_version_id, []))


class _QuantityRepo:
    def __init__(self, data: dict) -> None:
        self._data = data

    def replace_for_version(self, model_version_id: UUID, quantities: list[Quantity]) -> None:
        self._data["quantities"][model_version_id] = copy.deepcopy(quantities)

    def list_by_version(self, model_version_id: UUID, kind: QuantityKind | None = None) -> list[Quantity]:
        items = self._data["quantities"].get(model_version_id, [])
        if kind is not None:
            items = [q for q in items if q.kind == kind]
        return copy.deepcopy(items)


class _FindingRepo:
    def __init__(self, data: dict) -> None:
        self._data = data

    def replace_for_version(self, model_version_id: UUID, findings: list[QualityFinding]) -> None:
        self._data["findings"][model_version_id] = copy.deepcopy(findings)

    def list_by_version(
        self,
        model_version_id: UUID,
        severity: FindingSeverity | None = None,
        status: str | None = None,
    ) -> list[QualityFinding]:
        items = self._data["findings"].get(model_version_id, [])
        if severity is not None:
            items = [f for f in items if f.severity == severity]
        if status is not None:
            items = [f for f in items if f.status == status]
        return copy.deepcopy(items)


class InMemoryUnitOfWork:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store
        self._data = store.data
        self._bind_repos()

    def _bind_repos(self) -> None:
        self.projects = _ProjectRepo(self._data)
        self.models = _ModelRepo(self._data)
        self.elements = _ElementRepo(self._data)
        self.quantities = _QuantityRepo(self._data)
        self.findings = _FindingRepo(self._data)

    def __enter__(self) -> "InMemoryUnitOfWork":
        self._data = copy.deepcopy(self._store.data)
        self._bind_repos()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        return None

    def commit(self) -> None:
        for key in self._store.data:
            self._store.data[key] = copy.deepcopy(self._data[key])

    def rollback(self) -> None:
        self._data = copy.deepcopy(self._store.data)
        self._bind_repos()


class InMemoryJobQueue:
    def __init__(self) -> None:
        self.jobs: list[dict] = []

    def enqueue_ifc_processing(self, model_version_id: UUID) -> str:
        job_id = f"job-{len(self.jobs) + 1}"
        self.jobs.append(
            {
                "job_id": job_id,
                "type": "process_ifc",
                "model_version_id": str(model_version_id),
            }
        )
        return job_id
