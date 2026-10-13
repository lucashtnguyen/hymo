"""Read ordered EPA SWMM map geometry without editing the source document.

Author: Lucas HT Nguyen
Contact: https://github.com/lucashtnguyen
Date: 2026-10-13
Manually maintained. Geometry is map information, not hydraulic link length.
"""

from __future__ import annotations

import math
import re

from .document import SWMMDocument

_ASCII_UPPER = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", re.ASCII)


def read_vertices(document: SWMMDocument, object_id: str) -> tuple[tuple[float, float], ...]:
    """Read a link's interior map vertices in their original source order.

    Parameters
    ----------
    document : SWMMDocument
        Immutable lexical source document.
    object_id : str
        Link identifier. ASCII letters match case-insensitively; non-ASCII
        characters retain their exact spelling.

    Returns
    -------
    tuple of tuple of float
        Interior ``(x, y)`` points, ordered from inlet to outlet as supplied
        by the source. An absent link or VERTICES section returns an empty
        tuple. Endpoint coordinates are not included.

    Raises
    ------
    TypeError
        The document or requested identifier has the wrong type.
    ValueError
        The requested identifier is empty or contains SWMM separators, or
        any VERTICES record lacks exactly an ID and two finite ASCII numeric
        literals. Source-record errors include a one-based line number.

    Notes
    -----
    EPA SWMM 5.2 User's Manual Appendix D defines repeated Link/Xcoord/Ycoord
    rows in inlet-to-outlet order. Repeated IDs are therefore legal; points
    are neither sorted, deduplicated, clipped, nor assigned a coordinate
    system. Coordinates retain the source map's units and datum. Geometric
    distance is not used to infer or modify hydraulic conduit length.

    All VERTICES rows are checked, including rows for other links. This
    conservative contract rejects extra vendor fields, non-finite values,
    Python underscore numbers, and Unicode numeric digits. Original bytes,
    tokens, ordering, and comments are never changed.
    """
    if not isinstance(document, SWMMDocument):
        raise TypeError("document must be a SWMMDocument")
    if not isinstance(object_id, str):
        raise TypeError("object_id must be a string")
    if not object_id or any(character in " \t\r\n;\"" for character in object_id):
        raise ValueError("object_id must be a nonempty SWMM identifier without separators")
    wanted = object_id.translate(_ASCII_UPPER)
    points: list[tuple[float, float]] = []
    for record in document.records("VERTICES"):
        location = f"[VERTICES] at line {record.line_index + 1}"
        if len(record.tokens) != 3 or not record.tokens[0]:
            raise ValueError(f"{location}: expected exactly Link Xcoord Ycoord")
        identifier, x_token, y_token = record.tokens
        coordinates: list[float] = []
        for name, token in (("Xcoord", x_token), ("Ycoord", y_token)):
            if _NUMBER.fullmatch(token) is None:
                raise ValueError(f"{location}: {name} must be a finite ASCII numeric literal")
            value = float(token)
            if not math.isfinite(value):
                raise ValueError(f"{location}: {name} must be a finite ASCII numeric literal")
            coordinates.append(value)
        if identifier.translate(_ASCII_UPPER) == wanted:
            points.append((coordinates[0], coordinates[1]))
    return tuple(points)
