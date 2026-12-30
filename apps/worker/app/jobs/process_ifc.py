from reka_core.bootstrap import AppContainer
from uuid import UUID


def process_ifc_job(container: AppContainer, model_version_id: UUID):
    return container.process_ifc_job.execute(model_version_id)
