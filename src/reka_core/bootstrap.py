from collections.abc import Callable
from uuid import UUID

from reka_core.application.analytics.compare_versions import CompareModelVersionsUseCase
from reka_core.application.analytics.get_project_overview import GetProjectOverviewUseCase
from reka_core.application.extraction.list_elements import ListElementsUseCase
from reka_core.application.extraction.process_model_version import ProcessModelVersionUseCase
from reka_core.application.ingestion.process_ifc_job import ProcessIfcJobUseCase
from reka_core.application.ingestion.upload_ifc import UploadIfcModelUseCase
from reka_core.application.projects.manage_projects import (
    CreateProjectUseCase,
    DeleteProjectUseCase,
    GetProjectDetailsUseCase,
    ListProjectsUseCase,
)
from reka_core.application.quantities.get_quantities import GetQuantitiesUseCase
from reka_core.application.validation.run_quality_checks import RunQualityChecksUseCase
from reka_core.core.settings import AppSettings
from reka_core.domain.exceptions import EntityNotFoundError
from reka_core.infrastructure.ifc.ifcopenshell_parser import IfcOpenShellParser
from reka_core.infrastructure.persistence.sqlalchemy_uow import (
    SqlAlchemyUnitOfWork,
    create_session_factory,
)
from reka_core.infrastructure.queue.jobs import LocalThreadJobQueue, RedisJobQueue
from reka_core.infrastructure.storage.local import LocalFileStorage


class AppContainer:
    def __init__(
        self,
        settings: AppSettings,
        uow_factory: Callable | None = None,
        storage=None,
        job_queue=None,
        ifc_parser=None,
    ) -> None:
        self.settings = settings

        if uow_factory is None:
            session_factory = create_session_factory(
                settings.database_url,
                create_tables=settings.create_tables_on_startup,
            )
            uow_factory = lambda: SqlAlchemyUnitOfWork(session_factory)
        self.uow_factory = uow_factory

        self.storage = storage or LocalFileStorage(settings.storage_dir)
        self.ifc_parser = ifc_parser or IfcOpenShellParser()

        self.create_project = CreateProjectUseCase(self.uow_factory)
        self.list_projects = ListProjectsUseCase(self.uow_factory)
        self.get_project_details = GetProjectDetailsUseCase(self.uow_factory)
        self.delete_project = DeleteProjectUseCase(self.uow_factory)

        self.run_quality_checks = RunQualityChecksUseCase(self.uow_factory)
        self.process_model_version = ProcessModelVersionUseCase(
            self.uow_factory, self.storage, self.ifc_parser
        )
        self.process_ifc_job = ProcessIfcJobUseCase(
            self.process_model_version, self.run_quality_checks
        )
        self.get_project_overview = GetProjectOverviewUseCase(
            self.uow_factory, self.run_quality_checks
        )
        self.list_elements = ListElementsUseCase(self.uow_factory)
        self.get_quantities = GetQuantitiesUseCase(self.uow_factory)
        self.compare_versions = CompareModelVersionsUseCase(self.uow_factory)

        if job_queue is not None:
            self.job_queue = job_queue
        elif settings.redis_url:
            self.job_queue = RedisJobQueue(settings.redis_url)
        else:
            self.job_queue = LocalThreadJobQueue(self.process_ifc_job.execute)

        self.upload_ifc = UploadIfcModelUseCase(
            self.uow_factory,
            self.storage,
            self.job_queue,
            max_file_size_mb=settings.max_upload_size_mb,
        )

    def get_version_or_404(self, model_version_id: UUID):
        with self.uow_factory() as uow:
            version = uow.models.get_version(model_version_id)
        if version is None:
            raise EntityNotFoundError("ModelVersion", model_version_id)
        return version
