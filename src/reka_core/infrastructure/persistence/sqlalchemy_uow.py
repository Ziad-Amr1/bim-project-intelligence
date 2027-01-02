from uuid import UUID

from sqlalchemy import create_engine, delete, event, func, insert, inspect, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from reka_core.domain.elements.entities import Element, PropertyValue, SpatialLocation
from reka_core.domain.exceptions import DomainConflictError
from reka_core.domain.models.entities import Model, ModelVersion, ModelVersionStatus
from reka_core.domain.models.findings import FindingSeverity, QualityFinding
from reka_core.domain.projects.entities import Project
from reka_core.domain.quantities.entities import Quantity, QuantityKind, QuantitySourceType
from reka_core.infrastructure.persistence.orm import (
    Base,
    ElementORM,
    ModelORM,
    ModelVersionORM,
    ProjectORM,
    QualityFindingORM,
    QuantityORM,
)


def create_session_factory(database_url: str, create_tables: bool = False) -> sessionmaker[Session]:
    is_sqlite = database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)
    if is_sqlite and ":memory:" not in database_url:
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA journal_mode=WAL;")
                cursor.execute("PRAGMA busy_timeout=15000;")
                cursor.execute("PRAGMA foreign_keys=ON;")
            finally:
                cursor.close()
    if create_tables:
        Base.metadata.create_all(engine)
        if is_sqlite:
            insp = inspect(engine)
            if "elements" in insp.get_table_names():
                cols = {c["name"] for c in insp.get_columns("elements")}
                if "spatial" not in cols:
                    with engine.begin() as conn:
                        conn.execute(text("ALTER TABLE elements ADD COLUMN spatial JSON"))
    return sessionmaker(bind=engine, expire_on_commit=False)


def _flush_or_conflict(session: Session) -> None:
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise DomainConflictError(
            "Database uniqueness or integrity constraint violated"
        ) from exc


class SqlAlchemyUnitOfWork:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self._session: Session | None = None

    def __enter__(self) -> "SqlAlchemyUnitOfWork":
        self._session = self._session_factory()
        self.projects = _SqlProjectRepo(self._session)
        self.models = _SqlModelRepo(self._session)
        self.elements = _SqlElementRepo(self._session)
        self.quantities = _SqlQuantityRepo(self._session)
        self.findings = _SqlFindingRepo(self._session)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        try:
            if exc_type is not None:
                self.rollback()
        finally:
            if self._session is not None:
                self._session.close()
                self._session = None

    def commit(self) -> None:
        if self._session is not None:
            try:
                self._session.commit()
            except IntegrityError as exc:
                self._session.rollback()
                raise DomainConflictError(
                    "Database uniqueness or integrity constraint violated"
                ) from exc

    def rollback(self) -> None:
        if self._session is not None:
            self._session.rollback()


class _SqlProjectRepo:
    def __init__(self, session: Session) -> None:
        self._s = session

    def add(self, project: Project) -> None:
        self._s.add(
            ProjectORM(
                id=str(project.id),
                name=project.name,
                code=project.code,
                description=project.description,
                created_at=project.created_at,
                updated_at=project.updated_at,
            )
        )
        _flush_or_conflict(self._s)

    def get(self, project_id: UUID) -> Project | None:
        row = self._s.get(ProjectORM, str(project_id))
        return self._to_domain(row) if row else None

    def list_all(self) -> list[Project]:
        rows = self._s.scalars(select(ProjectORM).order_by(ProjectORM.created_at.desc())).all()
        return [self._to_domain(r) for r in rows]

    def get_by_code(self, code: str) -> Project | None:
        row = self._s.scalar(select(ProjectORM).where(ProjectORM.code == code))
        return self._to_domain(row) if row else None

    def delete(self, project_id: UUID) -> bool:
        pid = str(project_id)
        row = self._s.get(ProjectORM, pid)
        if row is None:
            return False
        model_ids = list(
            self._s.scalars(select(ModelORM.id).where(ModelORM.project_id == pid)).all()
        )
        if model_ids:
            version_ids = list(
                self._s.scalars(
                    select(ModelVersionORM.id).where(ModelVersionORM.model_id.in_(model_ids))
                ).all()
            )
            if version_ids:
                self._s.execute(
                    delete(QualityFindingORM).where(
                        QualityFindingORM.model_version_id.in_(version_ids)
                    )
                )
                self._s.execute(
                    delete(QuantityORM).where(QuantityORM.model_version_id.in_(version_ids))
                )
                self._s.execute(
                    delete(ElementORM).where(ElementORM.model_version_id.in_(version_ids))
                )
                self._s.execute(
                    delete(ModelVersionORM).where(ModelVersionORM.id.in_(version_ids))
                )
            self._s.execute(delete(ModelORM).where(ModelORM.id.in_(model_ids)))
        self._s.execute(delete(ProjectORM).where(ProjectORM.id == pid))
        _flush_or_conflict(self._s)
        return True

    @staticmethod
    def _to_domain(row: ProjectORM) -> Project:
        return Project(
            id=UUID(row.id),
            name=row.name,
            code=row.code,
            description=row.description,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )


class _SqlModelRepo:
    def __init__(self, session: Session) -> None:
        self._s = session

    def add_model(self, model: Model) -> None:
        self._s.add(
            ModelORM(
                id=str(model.id),
                project_id=str(model.project_id),
                name=model.name,
                source_model_identifier=model.source_model_identifier,
                discipline=model.discipline,
                created_at=model.created_at,
            )
        )
        _flush_or_conflict(self._s)

    def get_model(self, model_id: UUID) -> Model | None:
        row = self._s.get(ModelORM, str(model_id))
        return self._model_to_domain(row) if row else None

    def find_model_by_identifier(self, project_id: UUID, source_model_identifier: str) -> Model | None:
        row = self._s.scalar(
            select(ModelORM).where(
                ModelORM.project_id == str(project_id),
                ModelORM.source_model_identifier == source_model_identifier,
            )
        )
        return self._model_to_domain(row) if row else None

    def list_models(self, project_id: UUID | None = None) -> list[Model]:
        stmt = select(ModelORM)
        if project_id is not None:
            stmt = stmt.where(ModelORM.project_id == str(project_id))
        rows = self._s.scalars(stmt.order_by(ModelORM.created_at)).all()
        return [self._model_to_domain(r) for r in rows]

    def add_version(self, version: ModelVersion) -> None:
        self._s.add(self._version_to_orm(version))
        _flush_or_conflict(self._s)

    def update_version(self, version: ModelVersion) -> None:
        row = self._s.get(ModelVersionORM, str(version.id))
        if row is None:
            self.add_version(version)
            return
        row.status = version.status.value
        row.progress = version.progress
        row.processing_error = version.processing_error
        row.ifc_schema = version.ifc_schema
        row.file_uri = version.file_uri
        row.processed_at = version.processed_at
        row.processing_warnings = list(version.processing_warnings)
        _flush_or_conflict(self._s)

    def get_version(self, version_id: UUID) -> ModelVersion | None:
        row = self._s.get(ModelVersionORM, str(version_id))
        return self._version_from_orm(row) if row else None

    def find_version_by_idempotency_key(
        self,
        idempotency_key: str,
        model_id: UUID | None = None,
    ) -> ModelVersion | None:
        stmt = select(ModelVersionORM).where(ModelVersionORM.idempotency_key == idempotency_key)
        if model_id is not None:
            stmt = stmt.where(ModelVersionORM.model_id == str(model_id))
        row = self._s.scalars(stmt).first()
        return self._version_from_orm(row) if row else None

    def list_versions(
        self,
        model_id: UUID | None = None,
        project_id: UUID | None = None,
    ) -> list[ModelVersion]:
        stmt = select(ModelVersionORM)
        if model_id is not None:
            stmt = stmt.where(ModelVersionORM.model_id == str(model_id))
        if project_id is not None:
            model_ids = select(ModelORM.id).where(ModelORM.project_id == str(project_id))
            stmt = stmt.where(ModelVersionORM.model_id.in_(model_ids))
        rows = self._s.scalars(stmt.order_by(ModelVersionORM.uploaded_at.desc())).all()
        return [self._version_from_orm(r) for r in rows]

    def list_versions_by_status(self, status: ModelVersionStatus) -> list[ModelVersion]:
        rows = self._s.scalars(
            select(ModelVersionORM)
            .where(ModelVersionORM.status == status.value)
            .order_by(ModelVersionORM.uploaded_at)
        ).all()
        return [self._version_from_orm(r) for r in rows]

    @staticmethod
    def _model_to_domain(row: ModelORM) -> Model:
        return Model(
            id=UUID(row.id),
            project_id=UUID(row.project_id),
            name=row.name,
            source_model_identifier=row.source_model_identifier,
            discipline=row.discipline,
            created_at=row.created_at,
        )

    @staticmethod
    def _version_to_orm(v: ModelVersion) -> ModelVersionORM:
        return ModelVersionORM(
            id=str(v.id),
            model_id=str(v.model_id),
            version_label=v.version_label,
            source_application=v.source_application,
            ifc_schema=v.ifc_schema,
            export_configuration=v.export_configuration,
            file_name=v.file_name,
            file_uri=v.file_uri,
            file_size_bytes=v.file_size_bytes,
            file_hash=v.file_hash,
            idempotency_key=v.idempotency_key,
            status=v.status.value,
            progress=v.progress,
            processing_error=v.processing_error,
            processing_warnings=list(v.processing_warnings),
            uploaded_at=v.uploaded_at,
            processed_at=v.processed_at,
        )

    @staticmethod
    def _version_from_orm(row: ModelVersionORM) -> ModelVersion:
        return ModelVersion(
            id=UUID(row.id),
            model_id=UUID(row.model_id),
            version_label=row.version_label,
            source_application=row.source_application,
            file_name=row.file_name,
            file_hash=row.file_hash,
            idempotency_key=row.idempotency_key,
            ifc_schema=row.ifc_schema,
            export_configuration=row.export_configuration,
            file_uri=row.file_uri,
            file_size_bytes=row.file_size_bytes,
            status=ModelVersionStatus(row.status),
            progress=row.progress,
            processing_error=row.processing_error,
            processing_warnings=list(row.processing_warnings or []),
            uploaded_at=row.uploaded_at,
            processed_at=row.processed_at,
        )


class _SqlElementRepo:
    def __init__(self, session: Session) -> None:
        self._s = session

    def replace_for_version(self, model_version_id: UUID, elements: list[Element]) -> None:
        self._s.execute(delete(ElementORM).where(ElementORM.model_version_id == str(model_version_id)))
        if elements:
            rows = [
                {
                    "id": str(e.id),
                    "model_version_id": str(e.model_version_id),
                    "global_id": e.global_id,
                    "ifc_entity_type": e.ifc_entity_type,
                    "category": e.category,
                    "name": e.name,
                    "object_type": e.object_type,
                    "type_name": e.type_name,
                    "level_name": e.level_name,
                    "is_external": e.is_external,
                    "properties": [
                        {
                            "pset_name": p.pset_name,
                            "name": p.name,
                            "value": p.value,
                            "data_type": p.data_type,
                            "unit": p.unit,
                            "source_path": p.source_path,
                        }
                        for p in e.properties
                    ],
                    "material_names": list(e.material_names),
                    "spatial": (
                        {
                            "x": e.spatial.x,
                            "y": e.spatial.y,
                            "z": e.spatial.z,
                            "min_x": e.spatial.min_x,
                            "min_y": e.spatial.min_y,
                            "min_z": e.spatial.min_z,
                            "max_x": e.spatial.max_x,
                            "max_y": e.spatial.max_y,
                            "max_z": e.spatial.max_z,
                            "source": e.spatial.source,
                        }
                        if e.spatial is not None
                        else None
                    ),
                }
                for e in elements
            ]
            try:
                self._s.execute(insert(ElementORM), rows)
            except IntegrityError as exc:
                self._s.rollback()
                raise DomainConflictError(
                    "Database uniqueness or integrity constraint violated"
                ) from exc
        _flush_or_conflict(self._s)

    def list_by_version_filtered(
        self,
        model_version_id: UUID,
        *,
        category: str | None = None,
        level: str | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[Element], int]:
        conditions = [ElementORM.model_version_id == str(model_version_id)]
        if category:
            conditions.append(func.lower(ElementORM.category) == category.lower())
        if level:
            conditions.append(func.coalesce(ElementORM.level_name, "") == level)
        if search:
            pattern = f"%{search.lower()}%"
            conditions.append(
                or_(
                    func.lower(func.coalesce(ElementORM.name, "")).like(pattern),
                    func.lower(func.coalesce(ElementORM.global_id, "")).like(pattern),
                    func.lower(func.coalesce(ElementORM.type_name, "")).like(pattern),
                    func.lower(ElementORM.ifc_entity_type).like(pattern),
                )
            )

        total = int(
            self._s.scalar(select(func.count(ElementORM.id)).where(*conditions)) or 0
        )
        safe_offset = max(0, offset)
        safe_limit = max(1, min(1000, limit))
        rows = self._s.scalars(
            select(ElementORM)
            .where(*conditions)
            .order_by(
                ElementORM.category,
                func.coalesce(ElementORM.level_name, ""),
                func.coalesce(ElementORM.name, ""),
            )
            .offset(safe_offset)
            .limit(safe_limit)
        ).all()
        return [self._to_domain(r) for r in rows], total

    def list_by_version(self, model_version_id: UUID) -> list[Element]:
        rows = self._s.scalars(
            select(ElementORM).where(ElementORM.model_version_id == str(model_version_id))
        ).all()
        return [self._to_domain(r) for r in rows]

    @staticmethod
    def _to_domain(r: ElementORM) -> Element:
        return Element(
            id=UUID(r.id),
            model_version_id=UUID(r.model_version_id),
            global_id=r.global_id,
            ifc_entity_type=r.ifc_entity_type,
            category=r.category,
            name=r.name,
            object_type=r.object_type,
            type_name=r.type_name,
            level_name=r.level_name,
            is_external=r.is_external,
            properties=[PropertyValue(**p) for p in (r.properties or [])],
            material_names=list(r.material_names or []),
            spatial=SpatialLocation(**r.spatial) if isinstance(r.spatial, dict) else None,
        )


class _SqlQuantityRepo:
    def __init__(self, session: Session) -> None:
        self._s = session

    def replace_for_version(self, model_version_id: UUID, quantities: list[Quantity]) -> None:
        self._s.execute(delete(QuantityORM).where(QuantityORM.model_version_id == str(model_version_id)))
        if quantities:
            rows = [
                {
                    "id": str(q.id),
                    "model_version_id": str(q.model_version_id),
                    "element_id": str(q.element_id),
                    "element_global_id": q.element_global_id,
                    "element_category": q.element_category,
                    "name": q.name,
                    "kind": q.kind.value,
                    "value": q.value,
                    "unit": q.unit,
                    "source_type": q.source_type.value,
                    "qset_name": q.qset_name,
                    "is_estimated": q.is_estimated,
                }
                for q in quantities
            ]
            try:
                self._s.execute(insert(QuantityORM), rows)
            except IntegrityError as exc:
                self._s.rollback()
                raise DomainConflictError(
                    "Database uniqueness or integrity constraint violated"
                ) from exc
        _flush_or_conflict(self._s)

    def list_by_version(self, model_version_id: UUID, kind: QuantityKind | None = None) -> list[Quantity]:
        stmt = select(QuantityORM).where(QuantityORM.model_version_id == str(model_version_id))
        if kind is not None:
            stmt = stmt.where(QuantityORM.kind == kind.value)
        rows = self._s.scalars(stmt).all()
        return [
            Quantity(
                id=UUID(r.id),
                model_version_id=UUID(r.model_version_id),
                element_id=UUID(r.element_id),
                element_global_id=r.element_global_id,
                element_category=r.element_category,
                name=r.name,
                kind=QuantityKind(r.kind),
                value=r.value,
                unit=r.unit,
                source_type=QuantitySourceType(r.source_type),
                qset_name=r.qset_name,
                is_estimated=r.is_estimated,
            )
            for r in rows
        ]


class _SqlFindingRepo:
    def __init__(self, session: Session) -> None:
        self._s = session

    def replace_for_version(self, model_version_id: UUID, findings: list[QualityFinding]) -> None:
        self._s.execute(delete(QualityFindingORM).where(QualityFindingORM.model_version_id == str(model_version_id)))
        if findings:
            rows = [
                {
                    "id": str(f.id),
                    "model_version_id": str(f.model_version_id),
                    "element_id": str(f.element_id) if f.element_id else None,
                    "element_global_id": f.element_global_id,
                    "rule_id": f.rule_id,
                    "severity": f.severity.value,
                    "category": f.category,
                    "message": f.message,
                    "status": f.status,
                    "details": f.details,
                    "detected_at": f.detected_at,
                }
                for f in findings
            ]
            try:
                self._s.execute(insert(QualityFindingORM), rows)
            except IntegrityError as exc:
                self._s.rollback()
                raise DomainConflictError(
                    "Database uniqueness or integrity constraint violated"
                ) from exc
        _flush_or_conflict(self._s)

    def list_by_version(
        self,
        model_version_id: UUID,
        severity: FindingSeverity | None = None,
        status: str | None = None,
    ) -> list[QualityFinding]:
        stmt = select(QualityFindingORM).where(QualityFindingORM.model_version_id == str(model_version_id))
        if severity is not None:
            stmt = stmt.where(QualityFindingORM.severity == severity.value)
        if status is not None:
            stmt = stmt.where(QualityFindingORM.status == status)
        rows = self._s.scalars(stmt).all()
        return [
            QualityFinding(
                id=UUID(r.id),
                model_version_id=UUID(r.model_version_id),
                element_id=UUID(r.element_id) if r.element_id else None,
                element_global_id=r.element_global_id,
                rule_id=r.rule_id,
                severity=FindingSeverity(r.severity),
                category=r.category,
                message=r.message,
                status=r.status,
                details=r.details or {},
                detected_at=r.detected_at,
            )
            for r in rows
        ]
