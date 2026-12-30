import os
from pathlib import Path
from uuid import uuid4

import pytest

from reka_core.infrastructure.ifc.ifcopenshell_parser import IfcOpenShellParser

_WORKING_IFC = Path(
    os.environ.get("REKA_AUDIT_IFC_PATH", str(Path.home() / "Documents" / "Working.ifc"))
)


@pytest.mark.skipif(
    not _WORKING_IFC.exists(),
    reason="Reference IFC file Working.ifc not available (set REKA_AUDIT_IFC_PATH)",
)
def test_working_ifc_reference_extraction_counts():
    data = IfcOpenShellParser().parse(str(_WORKING_IFC), uuid4())

    assert data.schema == "IFC2X3"
    assert len(data.elements) == 15_598

    gids = [e.global_id for e in data.elements]
    assert len(set(gids)) == len(gids)
    assert all(len(g) == 22 for g in gids)

    assert sum(1 for e in data.elements if e.material_names) == 15_294
    assert sum(1 for e in data.elements if e.level_name) == 15_598
    assert len({e.level_name for e in data.elements}) == 18
    assert sum(1 for e in data.elements if e.type_name) == 15_525

    props = [p for e in data.elements for p in e.properties]
    assert len(props) == 88_269
    assert sum(1 for p in props if p.unit) == 7_926

    assert data.quantities == []
