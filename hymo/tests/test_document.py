"""Verify lexical SWMM reading and exact source retention.

Author: Lucas HT Nguyen
Contact: https://github.com/lucashtnguyen
Date: 2026-10-13
Manually maintained synthetic regression cases; no private model content.
"""

from dataclasses import FrozenInstanceError
import subprocess
import sys
from pathlib import Path

import pytest

from hymo import SWMMDocument, read_document


def test_preserves_source_bytes_newlines_comments_and_spans() -> None:
    """Source offsets must target only token lexemes in the original lines."""
    data = (
        b"; preamble\r\n[conduits] ; links\r\n; header\r\n"
        b"  P1\tN1 N2 100 0.013 0 0 ; retain me\r\n"
        b"\r\n[VENDOR_SECTION]\nopaque value\nlast line"
    )
    document = SWMMDocument.from_bytes(data)
    assert document.data == data
    assert "".join(document.lines) == document.text
    assert document.newline == "\r\n"
    assert tuple(document.sections) == ("CONDUITS", "VENDOR_SECTION")
    section = document.sections["CONDUITS"]
    assert (section.header_line, section.end_line) == (1, 5)
    record = document.records("[conduits]")[0]
    assert record.line_index == 3
    assert record.tokens == ("P1", "N1", "N2", "100", "0.013", "0", "0")
    assert tuple(document.lines[3][start:end] for start, end in record.spans) == record.tokens
    assert document.records("missing") == ()
    assert document.sections["VENDOR_SECTION"].end_line == len(document.lines)


def test_quoted_windows_paths_are_literal_and_spans_include_quotes() -> None:
    """POSIX escape processing must never strip Windows path backslashes."""
    data = b'[TIMESERIES]\nR1 FILE "C:\\input files\\rain.dat" ; comment\n'
    document = SWMMDocument.from_bytes(data)
    record = document.records("TIMESERIES")[0]
    assert record.tokens == ("R1", "FILE", r"C:\input files\rain.dat")
    start, end = record.spans[2]
    assert document.lines[1][start:end] == '"C:\\input files\\rain.dat"'


@pytest.mark.parametrize("ending", ["\n", "\r\n", "\r", ""])
def test_empty_and_comment_only_sections(ending: str) -> None:
    """Empty sections and all supported newline styles retain their boundaries."""
    document = SWMMDocument.from_bytes(f"[JUNCTIONS]{ending}".encode())
    assert document.records("junctions") == ()
    assert document.newline == (ending or "\n")
    assert document.sections["JUNCTIONS"].end_line == 1


def test_empty_document_and_preamble() -> None:
    """A reader retains sectionless content without inventing model objects."""
    document = SWMMDocument.from_bytes(b"")
    assert document.lines == ()
    assert dict(document.sections) == {}
    assert SWMMDocument.from_bytes(b"preamble\n; comment").data == b"preamble\n; comment"


def test_document_records_and_section_index_are_immutable() -> None:
    """Downstream writers cannot accidentally mutate the reader's state."""
    document = SWMMDocument.from_bytes(b"[JUNCTIONS]\nN1 0 5\n")
    with pytest.raises(FrozenInstanceError):
        document.text = "altered"  # type: ignore[misc]
    with pytest.raises(TypeError):
        document.sections["OTHER"] = document.sections["JUNCTIONS"]  # type: ignore[index]
    with pytest.raises(FrozenInstanceError):
        document.records("JUNCTIONS")[0].line_index = 8  # type: ignore[misc]


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"[CONDUITS]\n[conduits]\n", "Duplicate section"),
        (b"[CONDUITS]\n[XSECTIONS]\n[Conduits]\n", "Duplicate section"),
        (b"[CONDUITS broken\n", "Malformed section header"),
        (b'[FILES]\nUSE RAINFALL "unterminated\n', "Unmatched double quote"),
        (b'[FILES]\nUSE RAINFALL "a"b\n', "Quoted token lacks separator"),
        (b'[FILES]\nUSE RAINFALL "a;b.dat"\n', "Unmatched double quote"),
    ],
)
def test_rejects_ambiguous_source(data: bytes, message: str) -> None:
    """Unsafe section addresses and ambiguous tokens report explicit errors."""
    with pytest.raises(ValueError, match=message):
        SWMMDocument.from_bytes(data)


def test_semicolon_ends_unquoted_data_and_title_is_prose() -> None:
    """Follow EPA comments while allowing free-form quoted punctuation in TITLE."""
    document = SWMMDocument.from_bytes(
        b'[TITLE]\nThe "draft model\n[OPTIONS]\nFLOW_UNITS CFS;comment\n'
    )
    assert document.records("TITLE")[0].tokens == ("The", '"draft', "model")
    assert document.records("OPTIONS")[0].tokens == ("FLOW_UNITS", "CFS")


def test_non_ascii_character_offsets_and_bom() -> None:
    """Character spans and original bytes are both retained for UTF-8 sources."""
    data = '\ufeff[TAGS]\nNODE N1 "canal \u00e9"\n'.encode("utf-8")
    document = SWMMDocument.from_bytes(data)
    assert document.data == data
    assert document.text.startswith("\ufeff")
    record = document.records("TAGS")[0]
    assert record.tokens[-1] == "canal \u00e9"
    start, end = record.spans[-1]
    assert document.lines[1][start:end] == '"canal \u00e9"'
    assert SWMMDocument.from_bytes(data, encoding="utf-8-sig").data == data


def test_read_path_and_explicit_legacy_encoding(tmp_path: Path) -> None:
    """Byte reading avoids platform newline conversion or encoding guessing."""
    path = tmp_path / "model.inp"
    data = '[TAGS]\r\nNODE N1 "canal \u00e9"\r\n'.encode("cp1252")
    path.write_bytes(data)
    document = read_document(path, encoding="cp1252")
    assert document.data == data
    assert document.encoding == "cp1252"
    assert document.newline == "\r\n"
    with pytest.raises(UnicodeDecodeError):
        read_document(path)
    with pytest.raises(FileNotFoundError):
        read_document(tmp_path / "missing.inp")
    with pytest.raises(TypeError, match="must be bytes"):
        SWMMDocument.from_bytes("not bytes")  # type: ignore[arg-type]


def test_document_import_does_not_load_legacy_dependencies() -> None:
    """Fresh-process import proves the new reader does not initialize pandas."""
    result = subprocess.run(
        [sys.executable, "-c", (
            "import sys; import hymo; "
            "assert 'pandas' not in sys.modules; "
            "assert 'hymo.tests' not in sys.modules; "
            "assert hasattr(hymo, 'SWMMDocument'); "
            "assert 'SWMMInpFile' in dir(hymo); "
            "assert 'SWMMReportFile' in hymo.__all__"
        )],
        check=False, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr


def test_unknown_public_attribute_fails() -> None:
    """Lazy legacy exports keep normal Python attribute-error behavior."""
    import hymo

    with pytest.raises(AttributeError, match="no attribute"):
        getattr(hymo, "unsupported_reader")