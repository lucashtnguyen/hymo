"""Verify immutable field interpretation without source mutation.

Author: Lucas HT Nguyen
Contact: https://github.com/lucashtnguyen
Date: 2026-10-13
Manually maintained synthetic SWMM interpretation tests.
"""

from dataclasses import FrozenInstanceError

import pytest

from hymo import SECTION_SCHEMAS, SWMMDocument, SWMMRecord, interpret_fields
from hymo.schemas import DEFAULTS, FIELDS, REQUIRED


@pytest.mark.parametrize("section,row,expected", [
    ("JUNCTIONS", "N1 -5", {"invert_elevation": "-5", "max_depth": "0", "initial_depth": "0", "surcharge_depth": "0", "ponded_area": "0"}),
    ("CONDUITS", "P1 N1 N2 100.000 0.013 * -2", {"inlet_node": "N1", "outlet_node": "N2", "length": "100.000", "roughness": "0.013", "inlet_offset": "*", "outlet_offset": "-2", "initial_flow": "0", "max_flow": "0"}),
    ("XSECTIONS", "P1 CIRCULAR 1.5 0 0 0", {"shape": "CIRCULAR", "geom1": "1.5", "geom2": "0", "geom3": "0", "geom4": "0", "barrels": "1", "culvert": "0"}),
    ("COORDINATES", "N1 100 -200", {"x": "100", "y": "-200"}),
])
def test_named_values_optional_defaults_and_original_spelling(section: str, row: str, expected: dict[str, str]) -> None:
    """Field interpretation retains source units and string spelling exactly."""
    data = f"[{section}]\n{row}\n".encode()
    document = SWMMDocument.from_bytes(data)
    assert interpret_fields(f"[{section.lower()}]", document.records(section)[0]) == expected
    assert document.data == data


def test_optional_values_override_defaults_and_unknown_tails_remain_raw() -> None:
    """Only verified field names are interpreted; vendor values are not invented."""
    document = SWMMDocument.from_bytes(b"[XSECTIONS]\nP1 FORCE_MAIN 2 110 0 0 3 0 VENDOR\n")
    record = document.records("XSECTIONS")[0]
    values = interpret_fields("XSECTIONS", record)
    assert values["barrels"] == "3"
    assert values["geom2"] == "110"
    assert "VENDOR" not in values.values()
    assert record.tokens[-1] == "VENDOR"
    values["geom1"] = "100"
    assert interpret_fields("XSECTIONS", record)["geom1"] == "2"


@pytest.mark.parametrize("section,row", [
    ("JUNCTIONS", "N1"), ("CONDUITS", "P1 N1 N2 10 0.013 0"),
    ("XSECTIONS", "P1 CIRCULAR 1 0 0"), ("COORDINATES", "N1 0"),
])
def test_missing_required_fields_report_source_location(section: str, row: str) -> None:
    """Incomplete quantities are never silently supplied as engineering defaults."""
    document = SWMMDocument.from_bytes(f"[{section}]\n{row}\n".encode())
    with pytest.raises(ValueError, match="incomplete required fields at line 2"):
        interpret_fields(section, document.records(section)[0])


def test_empty_record_and_unsupported_interpretation_are_explicit() -> None:
    """Empty/missing contracts cannot masquerade as parsed engineering records."""
    record = SWMMRecord(0, (), ())
    with pytest.raises(ValueError, match="missing ID"):
        interpret_fields("JUNCTIONS", record)
    with pytest.raises(NotImplementedError, match="STUB_SECTION_INTERPRETATION"):
        interpret_fields("STREETS", record)


def test_schema_definitions_are_shared_and_immutable() -> None:
    """Editors use the single hymo contract rather than divergent field maps."""
    assert set(SECTION_SCHEMAS) == {"JUNCTIONS", "CONDUITS", "XSECTIONS", "COORDINATES"}
    for name, schema in SECTION_SCHEMAS.items():
        assert FIELDS[name] is schema.fields
        assert REQUIRED[name] == schema.required_count
        assert DEFAULTS[name] is schema.defaults
    with pytest.raises(TypeError):
        FIELDS["JUNCTIONS"] = ()  # type: ignore[index]
    with pytest.raises(TypeError):
        DEFAULTS["JUNCTIONS"]["max_depth"] = "999"  # type: ignore[index]
    with pytest.raises(FrozenInstanceError):
        SECTION_SCHEMAS["JUNCTIONS"].required_count = 100  # type: ignore[misc]