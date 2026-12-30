from collections import Counter
from pathlib import Path

import ifcopenshell
import ifcopenshell.util.element as ifc_element
import ifcopenshell.util.unit as ifc_unit

from reka_core.application.extraction.dto import ExtractedModelData
from reka_core.domain.elements.entities import Element, PropertyValue
from reka_core.domain.quantities.entities import (
    Quantity,
    QuantityKind,
    QuantitySourceType,
)

EXCLUDED_IFC_TYPES = (
    "IfcProject",
    "IfcSite",
    "IfcBuilding",
    "IfcBuildingStorey",
    "IfcSpace",
    "IfcSpatialZone",
    "IfcOpeningElement",
    "IfcAnnotation",
    "IfcGrid",
    "IfcCartesianPoint",
    "IfcRelDefinesByProperties",
)

CATEGORY_LABELS = {
    "IfcWall": "Walls",
    "IfcWallStandardCase": "Walls",
    "IfcDoor": "Doors",
    "IfcWindow": "Windows",
    "IfcSlab": "Slabs",
    "IfcBeam": "Beams",
    "IfcColumn": "Columns",
    "IfcStair": "Stairs",
    "IfcStairFlight": "Stair Flights",
    "IfcRailing": "Railings",
    "IfcRoof": "Roofs",
    "IfcFurnishingElement": "Furniture",
    "IfcFooting": "Foundations",
    "IfcPile": "Piles",
}


def category_for(ifc_type: str) -> str:
    if ifc_type in CATEGORY_LABELS:
        return CATEGORY_LABELS[ifc_type]
    return ifc_type[3:] if ifc_type.startswith("Ifc") else ifc_type


class IfcOpenShellParser:
    def parse(self, file_path: str, model_version_id) -> ExtractedModelData:
        ifc_file = ifcopenshell.open(str(Path(file_path)))
        schema = str(ifc_file.schema).upper()

        length_scale = self._safe_scale(ifc_file, "LENGTHUNIT")
        area_scale = self._safe_scale(ifc_file, "AREAUNIT")
        volume_scale = self._safe_scale(ifc_file, "VOLUMEUNIT")

        storey_names: dict[int, str] = {}
        for storey in ifc_file.by_type("IfcBuildingStorey"):
            storey_names[storey.id()] = storey.Name or f"Storey {storey.id()}"

        elements: list[Element] = []
        quantities: list[Quantity] = []
        warnings: list[str] = []

        products = ifc_file.by_type("IfcProduct")
        for product in products:
            if any(product.is_a(excluded) for excluded in EXCLUDED_IFC_TYPES):
                continue
            try:
                psets = ifc_element.get_psets(product, psets_only=True, should_inherit=True)
                qtos = ifc_element.get_psets(product, qtos_only=True, should_inherit=True)
            except Exception as exc:
                warnings.append(f"Failed reading properties for {product.is_a()}: {exc}")
                psets, qtos = {}, {}

            properties: list[PropertyValue] = []
            for pset_name, values in psets.items():
                for prop_name, prop_val in values.items():
                    if prop_name in ("id", "type") and prop_name == "id":
                        continue
                    clean_value, data_type = self._to_primitive(prop_val)
                    properties.append(
                        PropertyValue(
                            pset_name=str(pset_name),
                            name=str(prop_name),
                            value=clean_value,
                            data_type=data_type,
                            source_path=f"{pset_name}.{prop_name}",
                        )
                    )

            container = None
            try:
                container = ifc_element.get_container(product)
            except Exception:
                container = None
            level_name = None
            if container is not None and getattr(container, "Name", None):
                level_name = str(container.Name)
            elif container is not None and container.id() in storey_names:
                level_name = storey_names[container.id()]

            type_name = None
            try:
                type_entity = ifc_element.get_type(product)
                if type_entity is not None:
                    type_name = getattr(type_entity, "Name", None) or getattr(
                        type_entity, "ObjectType", None
                    )
            except Exception:
                type_name = None
            if not type_name and getattr(product, "ObjectType", None):
                type_name = str(product.ObjectType)

            material_names = self._extract_materials(product)

            is_external = self._bool_property(properties, "IsExternal")

            element = Element(
                model_version_id=model_version_id,
                global_id=str(getattr(product, "GlobalId", "") or f"ifc-{product.id()}"),
                ifc_entity_type=product.is_a(),
                category=category_for(product.is_a()),
                name=getattr(product, "Name", None) and str(product.Name),
                object_type=str(product.ObjectType) if getattr(product, "ObjectType", None) else None,
                type_name=str(type_name) if type_name else None,
                level_name=level_name,
                is_external=is_external,
                properties=properties,
                material_names=material_names,
            )
            elements.append(element)

            for qset_name, qvalues in qtos.items():
                for qname, qvalue in qvalues.items():
                    if isinstance(qvalue, tuple):
                        qvalue = qvalue[1] if len(qvalue) > 1 else None
                    if isinstance(qvalue, bool) or not isinstance(qvalue, (int, float)):
                        continue
                    kind, unit, scaled = self._classify_quantity(
                        str(qname), float(qvalue), length_scale, area_scale, volume_scale
                    )
                    if kind == QuantityKind.OTHER or scaled < 0:
                        continue
                    quantities.append(
                        Quantity(
                            model_version_id=model_version_id,
                            element_id=element.id,
                            element_global_id=element.global_id,
                            element_category=element.category,
                            name=str(qname),
                            kind=kind,
                            value=round(scaled, 6),
                            unit=unit,
                            source_type=QuantitySourceType.IFC_QUANTITY,
                            qset_name=str(qset_name),
                        )
                    )

        return ExtractedModelData(
            schema=schema,
            elements=elements,
            quantities=quantities,
            warnings=warnings,
        )

    @staticmethod
    def _safe_scale(ifc_file, unit_type: str) -> float:
        try:
            scale = ifc_unit.calculate_unit_scale(ifc_file, unit_type)
            return float(scale) if scale else 1.0
        except Exception:
            return 1.0

    @staticmethod
    def _to_primitive(value):
        if isinstance(value, tuple) and len(value) == 2 and isinstance(value[0], int):
            value = value[1]
        if isinstance(value, (str, int, float, bool)) or value is None:
            return value, type(value).__name__
        if isinstance(value, (list, tuple)):
            return ", ".join(str(v) for v in value), "array"
        return str(value), "string"

    @staticmethod
    def _bool_property(properties: list[PropertyValue], name: str) -> bool | None:
        for prop in properties:
            if prop.name.lower() == name.lower():
                if isinstance(prop.value, bool):
                    return prop.value
                if isinstance(prop.value, str):
                    return prop.value.strip().upper() in ("TRUE", "1", "YES")
        return None

    @staticmethod
    def _classify_quantity(
        name: str,
        value: float,
        length_scale: float,
        area_scale: float,
        volume_scale: float,
    ) -> tuple[QuantityKind, str, float]:
        lowered = name.lower()
        if "area" in lowered:
            return QuantityKind.AREA, "m2", value * area_scale
        if "volume" in lowered:
            return QuantityKind.VOLUME, "m3", value * volume_scale
        if "length" in lowered or "perimeter" in lowered or "width" in lowered or "height" in lowered:
            return QuantityKind.LENGTH, "m", value * length_scale
        if "count" in lowered or lowered.startswith("number"):
            return QuantityKind.COUNT, "count", value
        return QuantityKind.OTHER, "", value

    @staticmethod
    def _extract_materials(product) -> list[str]:
        try:
            material = ifc_element.get_material(product)
            if material is None:
                return []
            names: list[str] = []
            if getattr(material, "Name", None):
                names.append(str(material.Name))
            if getattr(material, "MaterialLayers", None):
                for layer in material.MaterialLayers:
                    layer_mat = getattr(layer, "Material", None)
                    if layer_mat is not None and getattr(layer_mat, "Name", None):
                        names.append(str(layer_mat.Name))
            if not names and hasattr(material, "Material") and material.Material is not None:
                if getattr(material.Material, "Name", None):
                    names.append(str(material.Material.Name))
            return list(dict.fromkeys(names))
        except Exception:
            return []
