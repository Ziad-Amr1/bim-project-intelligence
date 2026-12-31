UNIT_CONVERSION_FACTORS: dict[str, float] = {
    "m": 1.0,
    "meter": 1.0,
    "metre": 1.0,
    "cm": 0.01,
    "mm": 0.001,
    "in": 0.0254,
    "ft": 0.3048,
    "foot": 0.3048,
    "feet": 0.3048,
    "m2": 1.0,
    "sqm": 1.0,
    "m²": 1.0,
    "cm2": 0.0001,
    "mm2": 0.000001,
    "ft2": 0.09290304,
    "sqft": 0.09290304,
    "m3": 1.0,
    "m³": 1.0,
    "l": 0.001,
    "ft3": 0.028316846592,
    "count": 1.0,
    "no": 1.0,
    "pcs": 1.0,
    "kg": 1.0,
    "g": 0.001,
}

UNIT_DIMENSIONS: dict[str, str] = {
    "m": "length",
    "cm": "length",
    "mm": "length",
    "in": "length",
    "ft": "length",
    "m2": "area",
    "cm2": "area",
    "mm2": "area",
    "ft2": "area",
    "m3": "volume",
    "l": "volume",
    "count": "count",
    "kg": "mass",
    "g": "mass",
}


def normalize_unit(unit: str) -> str:
    cleaned = unit.strip().lower().replace("²", "2").replace("³", "3")
    aliases = {
        "meter": "m",
        "metre": "m",
        "sqm": "m2",
        "m²": "m2",
        "m³": "m3",
        "sqft": "ft2",
        "no": "count",
        "pcs": "count",
    }
    return aliases.get(cleaned, cleaned)


def convert_to_canonical(value: float, unit: str, target_unit: str) -> float:
    norm_unit = normalize_unit(unit)
    norm_target = normalize_unit(target_unit)
    factor = UNIT_CONVERSION_FACTORS.get(norm_unit)
    target_factor = UNIT_CONVERSION_FACTORS.get(norm_target)
    if factor is None or target_factor is None:
        raise ValueError(f"Unsupported unit conversion: '{unit}' -> '{target_unit}'")
    dim = UNIT_DIMENSIONS.get(norm_unit)
    target_dim = UNIT_DIMENSIONS.get(norm_target)
    if dim != target_dim:
        raise ValueError(
            f"Incompatible unit dimensions: '{unit}' ({dim or 'unknown'}) -> "
            f"'{target_unit}' ({target_dim or 'unknown'})"
        )
    return value * factor / target_factor
