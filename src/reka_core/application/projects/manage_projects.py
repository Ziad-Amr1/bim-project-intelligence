from uuid import UUID

from reka_core.application.ports import UoWFactory
from reka_core.domain.exceptions import (
    DomainConflictError,
    DomainValidationError,
    EntityNotFoundError,
)
from reka_core.domain.projects.entities import Project


class CreateProjectUseCase:
    def __init__(self, uow_factory: UoWFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self, name: str, code: str | None = None, description: str | None = None) -> Project:
        project = Project(name=name, code=code, description=description)
        try:
            with self._uow_factory() as uow:
                if project.code and uow.projects.get_by_code(project.code):
                    raise DomainValidationError(f"Project code '{project.code}' already exists")
                uow.projects.add(project)
                uow.commit()
        except DomainConflictError as exc:
            raise DomainValidationError(f"Project code '{project.code}' already exists") from exc
        return project


class ListProjectsUseCase:
    def __init__(self, uow_factory: UoWFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self) -> list[Project]:
        with self._uow_factory() as uow:
            return uow.projects.list_all()


class GetProjectDetailsUseCase:
    def __init__(self, uow_factory: UoWFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self, project_id: UUID):
        with self._uow_factory() as uow:
            project = uow.projects.get(project_id)
            if project is None:
                raise EntityNotFoundError("Project", project_id)
            models = uow.models.list_models(project_id=project.id)
            versions = uow.models.list_versions(project_id=project.id)
            return project, models, versions


class DeleteProjectUseCase:
    def __init__(self, uow_factory: UoWFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self, project_id: UUID) -> None:
        with self._uow_factory() as uow:
            deleted = uow.projects.delete(project_id)
            if not deleted:
                raise EntityNotFoundError("Project", project_id)
            uow.commit()
