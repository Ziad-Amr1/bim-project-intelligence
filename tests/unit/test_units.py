import pytest

from reka_core.domain.quantities.units import convert_to_canonical, normalize_unit


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("m", "m"),
        ("Metre", "m"),
        ("mm", "mm"),
        ("m²", "m2"),
        ("SQFT", "ft2"),
        ("PCS", "count"),
    ],
)
def test_normalize_unit(raw, expected):
    assert normalize_unit(raw) == expected


def test_length_and_area_conversions():
    assert convert_to_canonical(5000, "mm", "m") == pytest.approx(5.0)
    assert convert_to_canonical(1.0, "m", "mm") == pytest.approx(1000.0)
    assert convert_to_canonical(10.0, "ft2", "m2") == pytest.approx(0.9290304)


def test_unknown_unit_raises():
    with pytest.raises(ValueError):
        convert_to_canonical(10, "furlong", "m")
