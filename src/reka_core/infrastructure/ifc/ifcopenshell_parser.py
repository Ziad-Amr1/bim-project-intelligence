from collections import Counter
from pathlib import Path

import ifcopenshell
import ifcopenshell.util.element as ifc_element
import ifcopenshell.util.placement as ifc_placement
import ifcopenshell.util.unit as ifc_unit

from reka_core.application.extraction.dto import ExtractedModelData
from reka_core.domain.elements.entities import Element, PropertyValue, SpatialLocation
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


_QUANTITY_CLASS_SPECS: dict[str, tuple[str, QuantityKind, str, str]] = {
    "IfcQuantityArea": ("AreaValue", QuantityKind.AREA, "m2", "area"),
    "IfcQuantityVolume": ("VolumeValue", QuantityKind.VOLUME, "m3", "volume"),
    "IfcQuantityLength": ("LengthValue", QuantityKind.LENGTH, "m", "length"),
    "IfcQuantityCount": ("CountValue", QuantityKind.COUNT, "count", "count"),
    "IfcQuantityWeight": ("WeightValue", QuantityKind.WEIGHT, "kg", "mass"),
}


class IfcOpenShellParser:
    def parse(self, file_path: str, model_version_id) -> ExtractedModelData:
        ifc_file = ifcopenshell.open(str(Path(file_path)))
        schema = str(ifc_file.schema).upper()

        scales = {
            "length": self._safe_scale(ifc_file, "LENGTHUNIT"),
            "area": self._safe_scale(ifc_file, "AREAUNIT"),
            "volume": self._safe_scale(ifc_file, "VOLUMEUNIT"),
            "mass": self._safe_scale(ifc_file, "MASSUNIT") * 0.001,
            "count": 1.0,
        }

        storey_names: dict[int, str] = {}
        for storey in ifc_file.by_type("IfcBuildingStorey"):
            storey_names[storey.id()] = str(storey.Name) if storey.Name else f"Storey {storey.id()}"

        type_map: dict[int, object] = {}
        for rel in ifc_file.by_type("IfcRelDefinesByType"):
            for obj in rel.RelatedObjects:
                type_map[obj.id()] = rel.RelatingType

        project_unit_entities: dict[str, object] = {}
        for proj in ifc_file.by_type("IfcProject")[:1]:
            for u in getattr(getattr(proj, "UnitsInContext", None), "Units", None) or []:
                ut = getattr(u, "UnitType", None)
                if ut:
                    project_unit_entities[str(ut)] = u

        measure_unit_type_cache: dict[str, str | None] = {}
        unit_symbol_cache: dict[int, str | None] = {}
        prop_unit_map_cache: dict[int, dict[str, str | None]] = {}

        def unit_symbol_of(unit_entity) -> str | None:
            if unit_entity is None:
                return None
            uid = unit_entity.id()
            if uid not in unit_symbol_cache:
                try:
                    unit_symbol_cache[uid] = str(ifc_unit.get_unit_symbol(unit_entity)) or None
                except Exception:
                    unit_symbol_cache[uid] = None
            return unit_symbol_cache[uid]

        def prop_unit_map(pset_entity) -> dict[str, str | None]:
            pid = pset_entity.id()
            if pid not in prop_unit_map_cache:
                local: dict[str, str | None] = {}
                for pr in getattr(pset_entity, "HasProperties", None) or []:
                    pname = str(pr.Name)
                    u_ent = getattr(pr, "Unit", None) if pr.is_a("IfcPropertySingleValue") else None
                    if u_ent is None and pr.is_a("IfcPropertySingleValue"):
                        nom = getattr(pr, "NominalValue", None)
                        if nom is not None:
                            nom_cls = nom.is_a()
                            if nom_cls not in measure_unit_type_cache:
                                measure_unit_type_cache[nom_cls] = ifc_unit.get_measure_unit_type(nom_cls)
                            unit_type = measure_unit_type_cache[nom_cls]
                            if unit_type:
                                u_ent = project_unit_entities.get(unit_type)
                    local[pname] = unit_symbol_of(u_ent)
                prop_unit_map_cache[pid] = local
            return prop_unit_map_cache[pid]

        elements: list[Element] = []
        quantities: list[Quantity] = []
        warnings: list[str] = []
        negative_quantity_skips = 0

        products = ifc_file.by_type("IfcProduct")
        for product in products:
            if any(product.is_a(excluded) for excluded in EXCLUDED_IFC_TYPES):
                continue
            try:
                psets = ifc_element.get_psets(product, psets_only=True, should_inherit=True)
            except Exception as exc:
                warnings.append(f"Failed reading properties for {product.is_a()}: {exc}")
                psets = {}

            unit_lookup = self._unit_lookup_for_product(product, type_map.get(product.id()), prop_unit_map)

            properties: list[PropertyValue] = []
            for pset_name, values in psets.items():
                pset_units = unit_lookup.get(str(pset_name), {})
                for prop_name, prop_val in values.items():
                    if prop_name == "id":
                        continue
                    clean_value, data_type = self._to_primitive(prop_val)
                    unit_symbol = pset_units.get(str(prop_name))
                    properties.append(
                        PropertyValue(
                            pset_name=str(pset_name),
                            name=str(prop_name),
                            value=clean_value,
                            data_type=data_type,
                            unit=unit_symbol,
                            source_path=f"{pset_name}.{prop_name}",
                        )
                    )

            container = None
            try:
                container = ifc_element.get_container(product, ifc_class="IfcBuildingStorey")
            except Exception:
                container = None
            level_name = None
            if container is not None:
                if getattr(container, "Name", None):
                    level_name = str(container.Name)
                else:
                    level_name = storey_names.get(container.id())

            type_name = None
            type_entity = type_map.get(product.id())
            if type_entity is not None:
                raw_type = getattr(type_entity, "Name", None) or getattr(type_entity, "ObjectType", None)
                type_name = str(raw_type) if raw_type else None

            material_names = self._extract_materials(product)

            is_external = self._bool_property(properties, "IsExternal")
            spatial = self._extract_spatial(product, scales["length"])

            element = Element(
                model_version_id=model_version_id,
                global_id=str(getattr(product, "GlobalId", "") or "").strip(),
                ifc_entity_type=product.is_a(),
                category=category_for(product.is_a()),
                name=getattr(product, "Name", None) and str(product.Name),
                object_type=str(product.ObjectType) if getattr(product, "ObjectType", None) else None,
                type_name=type_name,
                level_name=level_name,
                is_external=is_external,
                properties=properties,
                material_names=material_names,
                spatial=spatial,
            )
            elements.append(element)

            qsets = self._quantity_sets_for_product(product, type_entity)
            for qset_name, qset_entity in qsets.items():
                for q in getattr(qset_entity, "Quantities", None) or []:
                    if not q.is_a("IfcPhysicalSimpleQuantity"):
                        continue
                    qcls = q.is_a()
                    spec = _QUANTITY_CLASS_SPECS.get(qcls)
                    if spec is not None:
                        attr, kind, unit, scale_key = spec
                        raw_value = getattr(q, attr, None)
                        if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
                            continue
                        scale = scales[scale_key]
                        q_unit = getattr(q, "Unit", None)
                        if q_unit is not None and kind != QuantityKind.COUNT:
                            scale = self._quantity_unit_scale(q_unit, kind)
                        scaled = float(raw_value) * scale
                    else:
                        raw_value = q[3] if len(q) > 3 else None
                        if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
                            continue
                        kind, unit, scaled = self._classify_quantity(
                            str(q.Name),
                            float(raw_value),
                            scales["length"],
                            scales["area"],
                            scales["volume"],
                            scales["mass"],
                        )
                    if kind == QuantityKind.OTHER:
                        continue
                    if scaled < 0:
                        negative_quantity_skips += 1
                        continue
                    quantities.append(
                        Quantity(
                            model_version_id=model_version_id,
                            element_id=element.id,
                            element_global_id=element.global_id,
                            element_category=element.category,
                            name=str(q.Name),
                            kind=kind,
                            value=round(scaled, 6),
                            unit=unit,
                            source_type=QuantitySourceType.IFC_QUANTITY,
                            qset_name=str(qset_name),
                        )
                    )

        if negative_quantity_skips:
            warnings.append(
                f"Skipped {negative_quantity_skips} negative quantity value(s) that violate non-negative quantity constraints"
            )

        return ExtractedModelData(
            schema=schema,
            elements=elements,
            quantities=quantities,
            warnings=warnings,
        )

    @staticmethod
    def _occurrence_definitions(product, want_qtos: bool) -> list:
        found = []
        for rel in getattr(product, "IsDefinedBy", None) or []:
            if not rel.is_a("IfcRelDefinesByProperties"):
                continue
            definition = rel.RelatingPropertyDefinition
            candidates = (
                list(definition.wrappedValue)
                if definition.is_a("IfcPropertySetDefinitionSet")
                else [definition]
            )
            for c in candidates:
                is_qto = c.is_a("IfcElementQuantity")
                is_pset = c.is_a("IfcPropertySet") or c.is_a("IfcPreDefinedPropertySet")
                if (want_qtos and is_qto) or (not want_qtos and is_pset):
                    found.append(c)
        return found

    def _unit_lookup_for_product(self, product, type_entity, prop_unit_map) -> dict[str, dict[str, str | None]]:
        lookup: dict[str, dict[str, str | None]] = {}
        if type_entity is not None:
            for ps in getattr(type_entity, "HasPropertySets", None) or []:
                if ps.is_a("IfcPropertySet") or ps.is_a("IfcPreDefinedPropertySet"):
                    lookup.setdefault(str(ps.Name), {}).update(prop_unit_map(ps))
        for ps in self._occurrence_definitions(product, want_qtos=False):
            lookup.setdefault(str(ps.Name), {}).update(prop_unit_map(ps))
        return lookup

    def _quantity_sets_for_product(self, product, type_entity) -> dict[str, object]:
        merged: dict[str, object] = {}
        if type_entity is not None:
            for q in getattr(type_entity, "HasPropertySets", None) or []:
                if q.is_a("IfcElementQuantity"):
                    merged[str(q.Name)] = q
        for q in self._occurrence_definitions(product, want_qtos=True):
            merged[str(q.Name)] = q
        return merged

    @staticmethod
    def _quantity_unit_scale(q_unit, kind: QuantityKind) -> float:
        scale = float(ifc_unit.get_unit_scale(q_unit))
        if kind == QuantityKind.WEIGHT:
            return scale * 0.001
        return scale

    @staticmethod
    def _extract_spatial(product, length_scale: float) -> SpatialLocation | None:
        placement = getattr(product, "ObjectPlacement", None)
        if placement is None:
            return None
        try:
            matrix = ifc_placement.get_local_placement(placement)
            x = round(float(matrix[0][3]) * length_scale, 4)
            y = round(float(matrix[1][3]) * length_scale, 4)
            z = round(float(matrix[2][3]) * length_scale, 4)
        except Exception:
            return None

        # Extract real IfcBoundingBox extents when present in the product representation.
        min_x = min_y = min_z = max_x = max_y = max_z = None
        source = "ifc_placement"
        try:
            rep = getattr(product, "Representation", None)
            for r in getattr(rep, "Representations", None) or []:
                for item in getattr(r, "Items", None) or []:
                    if item.is_a("IfcBoundingBox"):
                        corner = getattr(item, "Corner", None)
                        coords = getattr(corner, "Coordinates", None) or (0.0, 0.0, 0.0)
                        cx = float(coords[0]) * length_scale
                        cy = float(coords[1]) * length_scale
                        cz = float(coords[2]) * length_scale
                        dx = float(getattr(item, "XDim", 0.0) or 0.0) * length_scale
                        dy = float(getattr(item, "YDim", 0.0) or 0.0) * length_scale
                        dz = float(getattr(item, "ZDim", 0.0) or 0.0) * length_scale
                        min_x = round(x + cx, 4)
                        min_y = round(y + cy, 4)
                        min_z = round(z + cz, 4)
                        max_x = round(min_x + dx, 4)
                        max_y = round(min_y + dy, 4)
                        max_z = round(min_z + dz, 4)
                        x = round((min_x + max_x) / 2.0, 4)
                        y = round((min_y + max_y) / 2.0, 4)
                        z = round((min_z + max_z) / 2.0, 4)
                        source = "ifc_bounding_box"
                        break
                if source == "ifc_bounding_box":
                    break
        except Exception:
            pass

        return SpatialLocation(
            x=x,
            y=y,
            z=z,
            min_x=min_x,
            min_y=min_y,
            min_z=min_z,
            max_x=max_x,
            max_y=max_y,
            max_z=max_z,
            source=source,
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
        mass_scale: float = 0.001,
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
        if "weight" in lowered or "mass" in lowered:
            return QuantityKind.WEIGHT, "kg", value * mass_scale
        return QuantityKind.OTHER, "", value

    @classmethod
    def _extract_materials(cls, product) -> list[str]:
        try:
            material = ifc_element.get_material(product)
            return cls._material_names_from_definition(material)
        except Exception:
            return []

    @classmethod
    def _material_names_from_definition(cls, material, visited: set[int] | None = None) -> list[str]:
        if material is None:
            return []
        if visited is None:
            visited = set()
        if material.id() in visited:
            return []
        visited.add(material.id())

        names: list[str] = []

        def extend(vals):
            for v in vals:
                if v and v not in names:
                    names.append(v)

        if material.is_a("IfcMaterial"):
            if getattr(material, "Name", None):
                extend([str(material.Name)])
            return names

        if material.is_a("IfcMaterialLayerSetUsage"):
            for_layer_set = getattr(material, "ForLayerSet", None)
            extend(cls._material_names_from_definition(for_layer_set, visited))
            return names

        if material.is_a("IfcMaterialLayerSet"):
            for layer in getattr(material, "MaterialLayers", None) or []:
                extend(cls._material_names_from_definition(getattr(layer, "Material", None), visited))
            return names

        if material.is_a("IfcMaterialList"):
            for m in getattr(material, "Materials", None) or []:
                extend(cls._material_names_from_definition(m, visited))
            return names

        if material.is_a("IfcMaterialConstituentSet"):
            for c in getattr(material, "MaterialConstituents", None) or []:
                extend(cls._material_names_from_definition(getattr(c, "Material", None), visited))
            return names

        if material.is_a("IfcMaterialProfileSetUsage"):
            for_profile_set = getattr(material, "ForProfileSet", None)
            extend(cls._material_names_from_definition(for_profile_set, visited))
            return names

        if material.is_a("IfcMaterialProfileSet"):
            for p in getattr(material, "MaterialProfiles", None) or []:
                extend(cls._material_names_from_definition(getattr(p, "Material", None), visited))
            return names

        direct_mat = getattr(material, "Material", None)
        if direct_mat is not None and not material.is_a("IfcProduct"):
            extend(cls._material_names_from_definition(direct_mat, visited))
        return names
