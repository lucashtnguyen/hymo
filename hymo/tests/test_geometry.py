"""Verify ordered, read-only SWMM map geometry with synthetic inputs.

Author: Lucas HT Nguyen
Contact: https://github.com/lucashtnguyen
Date: 2026-10-13
Manually maintained; no private network identifiers or locations.
"""

import pytest

from hymo import SWMMDocument, read_vertices


def test_repeated_ids_follow_source_order_and_preserve_source() -> None:
    """Repeated map records remain ordered and comments/source bytes intact."""
    data = b"[VERTICES]\r\n; comment\r\nP1 3.0 -4\r\nOTHER 7 8\r\np1 +2e1 .5 ; inline\r\nP1 3 -4\r\n"
    document = SWMMDocument.from_bytes(data)
    assert read_vertices(document, "p1") == ((3.0, -4.0), (20.0, 0.5), (3.0, -4.0))
    assert read_vertices(document, "OTHER") == ((7.0, 8.0),)
    assert document.data == data
    assert document.lines[4] == "p1 +2e1 .5 ; inline\r\n"


@pytest.mark.parametrize("data", [b"", b"[VERTICES]\n", b"[VERTICES]\nOTHER 1 2\n"])
def test_missing_vertices_are_empty(data: bytes) -> None:
    """Straight links do not need an invented or inferred interior vertex."""
    assert read_vertices(SWMMDocument.from_bytes(data), "P1") == ()


def test_ascii_case_matching_does_not_conflate_unicode_identifiers() -> None:
    """EPA ASCII matching must not alias sharp-s to SS or dotless-i to I."""
    document = SWMMDocument.from_bytes("[VERTICES]\nPß 1 2\nPSS 3 4\nPı 5 6\nPI 7 8\n".encode())
    assert read_vertices(document, "pß") == ((1.0, 2.0),)
    assert read_vertices(document, "pss") == ((3.0, 4.0),)
    assert read_vertices(document, "pı") == ((5.0, 6.0),)
    assert read_vertices(document, "pi") == ((7.0, 8.0),)


@pytest.mark.parametrize("row", ["P1", "P1 1", "P1 1 2 EXTRA", '"" 1 2'])
def test_incomplete_or_extra_records_report_source_line(row: str) -> None:
    """Incomplete geometry is not silently accepted or repaired."""
    document = SWMMDocument.from_bytes(f"[VERTICES]\n; comment\n{row}\n".encode())
    with pytest.raises(ValueError, match=r"\[VERTICES\] at line 3: expected exactly"):
        read_vertices(document, "P1")


@pytest.mark.parametrize("value", ["NaN", "nan", "Inf", "-Infinity", "1e999", "1_000", "١", "１", "True", "0x10", "1D2", "1,2", "+", "."])
@pytest.mark.parametrize("axis", [0, 1])
def test_invalid_numeric_literals_report_source_line(value: str, axis: int) -> None:
    """Python-only and non-finite number formats cannot become map locations."""
    tokens = ["1", "2"]
    tokens[axis] = value
    document = SWMMDocument.from_bytes(f"[VERTICES]\nP1 {tokens[0]} {tokens[1]}\n".encode())
    with pytest.raises(ValueError, match=rf"at line 2: {'Xcoord' if axis == 0 else 'Ycoord'} must be a finite ASCII numeric literal"):
        read_vertices(document, "P1")


def test_invalid_unrequested_row_is_reported() -> None:
    """The documented validation contract covers the whole VERTICES section."""
    document = SWMMDocument.from_bytes(b"[VERTICES]\nP1 1 2\nOTHER 3 nan\n")
    with pytest.raises(ValueError, match="line 3"):
        read_vertices(document, "P1")


@pytest.mark.parametrize("identifier", ["", " ", "P 1", "P\t1", "P\n1", "P;1", 'P"1'])
def test_invalid_requested_identifier(identifier: str) -> None:
    """Empty or separator-bearing IDs fail rather than matching accidentally."""
    with pytest.raises(ValueError, match="object_id"):
        read_vertices(SWMMDocument.from_bytes(b""), identifier)


def test_invalid_argument_types() -> None:
    """Type contracts fail explicitly without mutating source content."""
    with pytest.raises(TypeError, match="document"):
        read_vertices(b"", "P1")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="object_id"):
        read_vertices(SWMMDocument.from_bytes(b""), 1)  # type: ignore[arg-type]
