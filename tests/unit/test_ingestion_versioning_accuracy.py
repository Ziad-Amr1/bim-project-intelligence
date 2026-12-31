import hashlib
from uuid import uuid4

import ifcopenshell
import ifcopenshell.guid as guid
import pytest

from reka_core.application.extraction.dto import ExtractedModelData
from reka_core.application.extraction.process_model_version import ProcessModelVersionUseCase
from reka_core.application.ingestion.dto import UploadIfcCommand
from reka_core.application.ingestion.upload_ifc import UploadIfcModelUseCase
from reka_core.application.projects.manage_projects import CreateProjectUseCase
from reka_core.domain.elements.entities import Element, PropertyValue
from reka_core.domain.exceptions import (
    DomainConflictError,
    DomainValidationError,
    InvalidStateTransitionError,
)
from reka_core.domain.models.entities import Model, ModelVersion, ModelVersionStatus
from reka_core.domain.projects.entities import Project
from reka_core.domain.quantities.units import convert_to_canonical
from reka_core.infrastructure.ifc.ifcopenshell_parser import IfcOpenShellParser
from reka_core.infrastructure.persistence.in_memory import InMemoryStore, InMemoryUnitOfWork
from reka_core.infrastructure.persistence.sqlalchemy_uow import (
    SqlAlchemyUnitOfWork,
    create_session_factory,
)


IFC_V1 = b"ISO-10303-21;\nHEADER;\nFILE_SCHEMA(('IFC2X3'));\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n"
IFC_V2 = b"ISO-10303-21;\nHEADER;\nFILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n#1=IFCWALL('x');\nENDSEC;\nEND-ISO-10303-21;\n"


class _DictStorage:
    def __init__(self):
        self.files: dict[str, bytes] = {}
        self.saved_keys: list[str] = []

    def save(self, object_key: str, content: bytes) -> str:
        self.saved_keys.append(object_key)
        uri = f"mem://{object_key}"
        self.files[uri] = content
        return uri

    def read(self, object_uri: str) -> bytes:
        return self.files[object_uri]


class _RecordingQueue:
    def __init__(self, fail: bool = False):
        self.jobs = []
        self.fail = fail

    def enqueue_ifc_processing(self, model_version_id):
        if self.fail:
            raise RuntimeError("broker offline")
        self.jobs.append(model_version_id)
        return f"job-{len(self.jobs)}"


@pytest.fixture(params=["memory", "sqlite"])
def any_uow_factory(request, tmp_path):
    if request.param == "memory":
        store = InMemoryStore()
        return lambda: InMemoryUnitOfWork(store)
    sf = create_session_factory(f"sqlite:///{tmp_path / 'uow.db'}", create_tables=True)
    return lambda: SqlAlchemyUnitOfWork(sf)


def _project(uow_factory, name="P", code=None) -> Project:
    p = Project(name=name, code=code)
    with uow_factory() as uow:
        uow.projects.add(p)
        uow.commit()
    return p


def _cmd(
    project_id,
    content=IFC_V1,
    key="key-1",
    identifier="ARC.rvt",
    file_name="model.ifc",
    **kw,
) -> UploadIfcCommand:
    return UploadIfcCommand(
        project_id=project_id,
        file_name=file_name,
        content=content,
        source_application=kw.pop("source_application", "Revit"),
        source_model_identifier=identifier,
        idempotency_key=key,
        **kw,
    )


def _uploader(uow_factory, storage=None, queue=None) -> UploadIfcModelUseCase:
    return UploadIfcModelUseCase(
        uow_factory,
        storage or _DictStorage(),
        queue or _RecordingQueue(),
    )


def test_idempotency_scoped_per_model_and_project(any_uow_factory):
    storage, queue = _DictStorage(), _RecordingQueue()
    uploader = _uploader(any_uow_factory, storage, queue)
    p1 = _project(any_uow_factory, "P1")
    p2 = _project(any_uow_factory, "P2")

    v1 = uploader.execute(_cmd(p1.id, IFC_V1, key="shared", identifier="ARC"))
    v2 = uploader.execute(_cmd(p2.id, IFC_V2, key="shared", identifier="ARC"))
    v3 = uploader.execute(_cmd(p1.id, IFC_V2, key="shared", identifier="STR"))

    assert len({v1.id, v2.id, v3.id}) == 3
    assert v1.file_hash == hashlib.sha256(IFC_V1).hexdigest()
    assert v2.file_hash == hashlib.sha256(IFC_V2).hexdigest()
    assert set(queue.jobs) == {v1.id, v2.id, v3.id}
    assert len(queue.jobs) == 3

    with any_uow_factory() as uow:
        m2 = uow.models.get_model(v2.model_id)
        assert m2 is not None and m2.project_id == p2.id
        assert uow.models.find_version_by_idempotency_key("shared", model_id=v3.model_id).id == v3.id
        assert uow.models.find_version_by_idempotency_key("shared") is not None


def test_padded_identifier_and_key_replay_no_duplicates(any_uow_factory):
    storage, queue = _DictStorage(), _RecordingQueue()
    uploader = _uploader(any_uow_factory, storage, queue)
    p = _project(any_uow_factory)

    v1 = uploader.execute(
        _cmd(p.id, IFC_V1, key=" k1 ", identifier="  ARC.rvt  ", model_name="   ")
    )
    v2 = uploader.execute(_cmd(p.id, IFC_V1, key="k1", identifier="ARC.rvt"))
    v3 = uploader.execute(_cmd(p.id, IFC_V1, key=" k1 ", identifier=" ARC.rvt"))

    assert v1.id == v2.id == v3.id
    assert v1.idempotency_key == "k1"
    assert v1.ifc_schema == "IFC2X3"
    assert queue.jobs == [v1.id]
    assert len(storage.saved_keys) == 1
    with any_uow_factory() as uow:
        models = uow.models.list_models(project_id=p.id)
        assert len(models) == 1
        assert models[0].source_model_identifier == "ARC.rvt"
        assert models[0].name == "ARC.rvt"
        assert len(uow.models.list_versions(model_id=models[0].id)) == 1


def test_key_reuse_different_content_conflicts(any_uow_factory):
    storage, queue = _DictStorage(), _RecordingQueue()
    uploader = _uploader(any_uow_factory, storage, queue)
    p = _project(any_uow_factory)

    v1 = uploader.execute(_cmd(p.id, IFC_V1, key="k"))
    with pytest.raises(DomainConflictError, match="idempotency_key"):
        uploader.execute(_cmd(p.id, IFC_V2, key="k"))

    assert queue.jobs == [v1.id]
    assert len(storage.saved_keys) == 1
    with any_uow_factory() as uow:
        assert len(uow.models.list_versions(project_id=p.id)) == 1

    v2 = uploader.execute(_cmd(p.id, IFC_V2, key="k2"))
    assert v2.id != v1.id and len(queue.jobs) == 2


def test_blank_fields_and_string_length_limits_rejected(any_uow_factory):
    uploader = _uploader(any_uow_factory)
    p = _project(any_uow_factory)

    for bad_cmd in (
        _cmd(p.id, identifier="   "),
        _cmd(p.id, key="   "),
        _cmd(p.id, key="x" * 256),
        _cmd(p.id, source_application=" "),
        _cmd(p.id, export_configuration="e" * 256),
    ):
        with pytest.raises(DomainValidationError):
            uploader.execute(bad_cmd)

    with any_uow_factory() as uow:
        assert uow.models.list_models(project_id=p.id) == []

    v = uploader.execute(_cmd(p.id, model_name="   ", version_label="  "))
    assert v.version_label.strip()


def test_filename_sanitization_removes_paths_and_traversal(any_uow_factory):
    storage = _DictStorage()
    uploader = _uploader(any_uow_factory, storage=storage)
    p = _project(any_uow_factory)

    v = uploader.execute(
        _cmd(p.id, identifier="TR", file_name=r"C:\fakepath\..\..\Tower A.ifc")
    )
    assert v.file_name == "Tower A.ifc"
    assert ".." not in storage.saved_keys[0].split("/")
    assert storage.saved_keys[0].endswith("_Tower A.ifc")

    v2 = uploader.execute(_cmd(p.id, identifier="TR", file_name="../../dir/second.ifc", key="k2"))
    assert v2.file_name == "second.ifc"


def test_enqueue_failure_marks_version_failed_not_stuck_queued(any_uow_factory):
    queue = _RecordingQueue(fail=True)
    uploader = _uploader(any_uow_factory, queue=queue)
    p = _project(any_uow_factory)

    with pytest.raises(RuntimeError, match="broker offline"):
        uploader.execute(_cmd(p.id))

    with any_uow_factory() as uow:
        versions = uow.models.list_versions(project_id=p.id)
        assert len(versions) == 1
        assert versions[0].status == ModelVersionStatus.FAILED
        assert versions[0].processing_error.startswith("Failed to enqueue processing job:")


def test_project_code_normalization_and_case_parity(any_uow_factory):
    assert Project(name="A", code="   ").code is None
    assert Project(name="A", code=None).code is None
    with pytest.raises(DomainValidationError):
        Project(name="A", code="c" * 65)

    p1 = _project(any_uow_factory, "P1", code="   ")
    p2 = _project(any_uow_factory, "P2", code="   ")
    assert p1.id != p2.id

    creator = CreateProjectUseCase(any_uow_factory)
    creator.execute("Tower Upper", code="TA")
    with pytest.raises(DomainValidationError):
        creator.execute("Duplicate Upper", code="TA")
    lower = creator.execute("Tower Lower", code="ta")
    assert lower.code == "ta"


def test_repo_uniqueness_raises_domain_conflict(any_uow_factory):
    p = _project(any_uow_factory)
    m = Model(project_id=p.id, name="ARC", source_model_identifier="ARC")
    with any_uow_factory() as uow:
        uow.models.add_model(m)
        uow.commit()

    with any_uow_factory() as uow:
        with pytest.raises(DomainConflictError):
            uow.models.add_model(Model(project_id=p.id, name="ARC2", source_model_identifier="ARC"))
        uow.rollback()
        assert uow.models.get_model(m.id) is not None

    mv = ModelVersion(
        model_id=m.id,
        version_label="R1",
        source_application="Revit",
        file_name="a.ifc",
        file_hash="h1",
        idempotency_key="same-key",
    )
    with any_uow_factory() as uow:
        uow.models.add_version(mv)
        uow.commit()
        with pytest.raises(DomainConflictError):
            uow.models.add_version(
                ModelVersion(
                    model_id=m.id,
                    version_label="R2",
                    source_application="Revit",
                    file_name="b.ifc",
                    file_hash="h2",
                    idempotency_key="same-key",
                )
            )
        uow.rollback()
        assert [v.id for v in uow.models.list_versions(model_id=m.id)] == [mv.id]


def _run_version_race(uow_factory, winner_bytes: bytes):
    p = _project(uow_factory)
    queue = _RecordingQueue()
    state = {"done": False}

    class _WrappedUow:
        def __init__(self):
            self._uow = uow_factory()

        def __getattr__(self, name):
            return getattr(self._uow, name)

        def __enter__(self):
            inner = self._uow.__enter__()
            self.models = self._wrap_models(inner.models)
            return self

        def __exit__(self, *exc):
            return self._uow.__exit__(*exc)

        def commit(self):
            self._uow.commit()

        def rollback(self):
            self._uow.rollback()

        def _wrap_models(self, real_models):
            class _Models:
                def __getattr__(self, name):
                    return getattr(real_models, name)

                def add_version(self, version):
                    if not state["done"]:
                        state["done"] = True
                        winner = ModelVersion(
                            model_id=version.model_id,
                            version_label="winner",
                            source_application="Revit",
                            file_name="winner.ifc",
                            file_hash=hashlib.sha256(winner_bytes).hexdigest(),
                            idempotency_key=version.idempotency_key,
                        )
                        with uow_factory() as wuow:
                            wuow.models.add_version(winner)
                            wuow.commit()
                        try:
                            real_models.add_version(version)
                        except DomainConflictError:
                            raise
                        raise DomainConflictError("Simulated concurrent insert conflict")
                    return real_models.add_version(version)

            return _Models()

    uploader = _uploader(lambda: _WrappedUow(), _DictStorage(), queue)
    return uploader.execute(_cmd(p.id, IFC_V1, key="race-key")), queue


def test_concurrent_race_resolves_to_winner_with_same_hash(any_uow_factory):
    winner_same, queue_same = _run_version_race(any_uow_factory, IFC_V1)
    assert winner_same.version_label == "winner"
    assert winner_same.file_hash == hashlib.sha256(IFC_V1).hexdigest()
    assert queue_same.jobs == []


def test_concurrent_race_with_different_hash_raises_conflict(any_uow_factory):
    with pytest.raises(DomainConflictError, match="different IFC file"):
        _run_version_race(any_uow_factory, IFC_V2)


class _StubParser:
    def __init__(self, data: ExtractedModelData):
        self._data = data

    def parse(self, file_path: str, model_version_id):
        return self._data


def _seed_queued_version(uow_factory, storage, content=b"ISO-10303-21;") -> ModelVersion:
    p = _project(uow_factory)
    m = Model(project_id=p.id, name="M", source_model_identifier="M")
    uri = storage.save("uploads/a.ifc", content)
    mv = ModelVersion(
        model_id=m.id,
        version_label="R1",
        source_application="Revit",
        file_name="a.ifc",
        file_hash=hashlib.sha256(content).hexdigest(),
        idempotency_key=f"idem-{uuid4().hex}",
        file_uri=uri,
    )
    with uow_factory() as uow:
        uow.models.add_model(m)
        uow.models.add_version(mv)
        uow.commit()
    return mv


def test_duplicate_globalids_fail_version_atomically(any_uow_factory):
    storage = _DictStorage()
    mv = _seed_queued_version(any_uow_factory, storage)
    elems = [
        Element(model_version_id=mv.id, global_id="DUP123", ifc_entity_type="IfcWall", category="Walls"),
        Element(model_version_id=mv.id, global_id="DUP123", ifc_entity_type="IfcWall", category="Walls"),
    ]
    parser = _StubParser(ExtractedModelData(schema="IFC2X3", elements=elems))
    uc = ProcessModelVersionUseCase(any_uow_factory, storage, parser)

    with pytest.raises(DomainValidationError, match="duplicate element GlobalIds"):
        uc.execute(mv.id)

    with any_uow_factory() as uow:
        refreshed = uow.models.get_version(mv.id)
        assert refreshed.status == ModelVersionStatus.FAILED
        assert "duplicate element GlobalIds" in refreshed.processing_error
        assert uow.elements.list_by_version(mv.id) == []


def test_missing_globalid_rejected_without_fabrication_on_real_ifc(any_uow_factory, tmp_path):
    f = ifcopenshell.file(schema="IFC2X3")
    mm = f.create_entity("IfcSIUnit", Prefix="MILLI", Name="METRE", UnitType="LENGTHUNIT")
    ua = f.create_entity("IfcUnitAssignment", Units=[mm])
    f.create_entity("IfcProject", GlobalId=guid.new(), Name="P", UnitsInContext=ua)
    w = f.create_entity("IfcWall", GlobalId=guid.new(), Name="NoGid")
    w.GlobalId = ""
    ifc_path = tmp_path / "no_gid.ifc"
    f.write(str(ifc_path))
    raw_bytes = ifc_path.read_bytes()

    parsed = IfcOpenShellParser().parse(str(ifc_path), uuid4())
    wall = next(e for e in parsed.elements if e.ifc_entity_type == "IfcWall")
    assert wall.global_id == ""

    storage = _DictStorage()
    mv = _seed_queued_version(any_uow_factory, storage, raw_bytes)
    uc = ProcessModelVersionUseCase(any_uow_factory, storage, IfcOpenShellParser())
    with pytest.raises(DomainValidationError, match="without a GlobalId"):
        uc.execute(mv.id)

    with any_uow_factory() as uow:
        assert uow.models.get_version(mv.id).status == ModelVersionStatus.FAILED
        assert uow.elements.list_by_version(mv.id) == []


def test_processing_warnings_persisted_and_reset_on_retry(any_uow_factory):
    storage = _DictStorage()
    mv = _seed_queued_version(any_uow_factory, storage)
    elem = Element(
        model_version_id=mv.id,
        global_id="Wall001",
        ifc_entity_type="IfcWall",
        category="Walls",
        object_type="RawObj",
        type_name="TypeName",
        properties=[PropertyValue(pset_name="Pset_A", name="P", value=10.0, unit="mm", source_path="Pset_A.P")],
        material_names=["Concrete"],
    )
    warning = "Skipped 2 negative quantity value(s) that violate non-negative quantity constraints"
    parser = _StubParser(
        ExtractedModelData(schema="IFC2X3", elements=[elem], quantities=[], warnings=[warning])
    )
    uc = ProcessModelVersionUseCase(any_uow_factory, storage, parser)
    result = uc.execute(mv.id)
    assert result.status == ModelVersionStatus.PROCESSED
    assert result.processing_warnings == [warning]

    with any_uow_factory() as uow:
        stored = uow.models.get_version(mv.id)
        assert stored.processing_warnings == [warning]
        assert stored.processed_at is not None
        stored_el = uow.elements.list_by_version(mv.id)[0]
        assert stored_el.object_type == "RawObj"
        assert stored_el.properties[0].unit == "mm"
        assert stored_el.properties[0].source_path == "Pset_A.P"
        assert stored_el.material_names == ["Concrete"]

    with pytest.raises(InvalidStateTransitionError):
        stored.start_processing()

    stored.mark_failed("previous failure")
    stored.processing_warnings = [warning]
    stored.start_processing()
    assert stored.processing_warnings == []
    assert stored.processed_at is None


def test_unit_conversion_dimensions_and_valid_units():
    assert convert_to_canonical(1000, "g", "kg") == pytest.approx(1.0)
    assert convert_to_canonical(1, "l", "m3") == pytest.approx(0.001)
    assert convert_to_canonical(1, "ft", "m") == pytest.approx(0.3048)
    assert convert_to_canonical(2, "pcs", "count") == pytest.approx(2.0)

    for u, target in (("m", "m3"), ("kg", "m"), ("count", "kg"), ("m2", "m3")):
        with pytest.raises(ValueError, match="Incompatible unit dimensions"):
            convert_to_canonical(1, u, target)


def test_property_value_bare_name_lookup_is_first_match_contract():
    el = Element(
        model_version_id=uuid4(),
        global_id="G",
        ifc_entity_type="IfcWall",
        category="Walls",
        properties=[
            PropertyValue(pset_name="Pset_A", name="Code", value="A1"),
            PropertyValue(pset_name="Pset_B", name="code", value="B2"),
        ],
    )
    assert el.property_value("CODE") == "A1"
    assert el.missing_required_properties(("code",)) == []
