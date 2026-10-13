"""Interpret supported EPA SWMM section fields without editing or writing.

Author: Lucas HT Nguyen
Contact: https://github.com/lucashtnguyen
Date: 2026-10-13
Manually maintained. Lexical source is retained by hymo.document; SHMM owns edits.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from .document import SWMMRecord


@dataclass(frozen=True, slots=True)
class SectionSchema:
    """Immutable field interpretation contract for one supported section.

    Parameters
    ----------
    fields : tuple of str
        Named fields in source order, excluding object ID.
    required_count : int
        Required leading field count under this conservative contract.
    defaults : mapping of str to str
        Documented textual defaults for absent optional fields.

    Notes
    -----
    Quantities remain strings in the source model's units. Unit selection,
    coordinate systems, LINK_OFFSETS and force-main conventions depend on
    model options and require downstream engineering validation.
    """

    fields: tuple[str, ...]
    required_count: int
    defaults: Mapping[str, str]


# EPA SWMM 5.2 Appendix D/source field order. This first contract deliberately
# requires all geometric placeholders for cross-sections, even when a solver
# shape ignores them. It never infers missing required engineering quantities.
SECTION_SCHEMAS: Mapping[str, SectionSchema] = MappingProxyType({
    "JUNCTIONS": SectionSchema(
        ("invert_elevation", "max_depth", "initial_depth", "surcharge_depth", "ponded_area"),
        1,
        MappingProxyType({"max_depth": "0", "initial_depth": "0", "surcharge_depth": "0", "ponded_area": "0"}),
    ),
    "CONDUITS": SectionSchema(
        ("inlet_node", "outlet_node", "length", "roughness", "inlet_offset", "outlet_offset", "initial_flow", "max_flow"),
        6,
        MappingProxyType({"initial_flow": "0", "max_flow": "0"}),
    ),
    "XSECTIONS": SectionSchema(
        ("shape", "geom1", "geom2", "geom3", "geom4", "barrels", "culvert"),
        5,
        MappingProxyType({"barrels": "1", "culvert": "0"}),
    ),
    "COORDINATES": SectionSchema(("x", "y"), 2, MappingProxyType({})),
})

# Compatibility names share the immutable schema definitions rather than
# duplicating field order and defaults in a downstream model editor.
FIELDS: Mapping[str, tuple[str, ...]] = MappingProxyType({
    name: schema.fields for name, schema in SECTION_SCHEMAS.items()
})
REQUIRED: Mapping[str, int] = MappingProxyType({
    name: schema.required_count for name, schema in SECTION_SCHEMAS.items()
})
DEFAULTS: Mapping[str, Mapping[str, str]] = MappingProxyType({
    name: schema.defaults for name, schema in SECTION_SCHEMAS.items()
})


def interpret_fields(section: str, record: SWMMRecord) -> dict[str, str]:
    """Read supported named fields and optional defaults from a lexical record.

    Parameters
    ----------
    section : str
        Case-insensitive section name, with or without brackets.
    record : SWMMRecord
        A record whose first token is its object ID.

    Returns
    -------
    dict of str to str
        Supported field values and documented absent optional defaults.
        Extra tokens are not assigned invented names; they remain intact in
        the immutable source record and original document.

    Raises
    ------
    ValueError
        Required fields or the record's object ID are missing.
    NotImplementedError
        No verified named-field contract exists for the section.

    Notes
    -----
    This function interprets field positions, not physical validity. It does
    not alter the input record, convert units, or serialize a model.
    """
    name = section.strip().strip("[]").upper()
    schema = SECTION_SCHEMAS.get(name)
    if schema is None:
        raise NotImplementedError(f"STUB_SECTION_INTERPRETATION: [{name}] named fields are deferred")
    if len(record.tokens) <= schema.required_count:
        identifier = record.tokens[0] if record.tokens else "<missing ID>"
        raise ValueError(f"[{name}] {identifier}: incomplete required fields at line {record.line_index + 1}")
    values = dict(schema.defaults)
    values.update(zip(schema.fields, record.tokens[1:]))
    return values