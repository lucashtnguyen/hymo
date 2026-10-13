"""Read SWMM INP documents without modifying or serializing their contents.

Author: Lucas HT Nguyen
Contact: https://github.com/lucashtnguyen
Date: 2026-10-13
Manually maintained. Provides lexical source information to downstream editors.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from types import MappingProxyType
from typing import Mapping

_HEADER = re.compile(r"^\s*\[([A-Za-z][A-Za-z0-9_]*)\]\s*(?:;[^\r\n]*)?$")
_NEWLINE = re.compile(r"\r\n|\r|\n")
_SEPARATORS = " \t\r\n"


@dataclass(frozen=True, slots=True)
class SWMMRecord:
    """Immutable lexical record and locations in the original document.

    Parameters
    ----------
    line_index : int
        Zero-based source line index.
    tokens : tuple of str
        Lexical values; surrounding double quotes are removed.
    spans : tuple of tuple of int
        Start and exclusive end character offsets in the source line.
        A quoted token's span includes both quotes. Offsets are characters,
        not bytes, so they remain valid for non-ASCII text.

    Notes
    -----
    No numeric conversion, unit interpretation, or semantic validation occurs.
    """

    line_index: int
    tokens: tuple[str, ...]
    spans: tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class SWMMSection:
    """Immutable section boundaries and lexical records.

    Parameters
    ----------
    name : str
        Uppercase section name without brackets.
    header_line : int
        Zero-based header line index.
    end_line : int
        Exclusive section end, immediately before the next section header.
    records : tuple of SWMMRecord
        Nonempty data lines, excluding comments and the section header.
    """

    name: str
    header_line: int
    end_line: int
    records: tuple[SWMMRecord, ...]


@dataclass(frozen=True, slots=True)
class SWMMDocument:
    """Read-only SWMM document with original bytes and lexical source spans.

    Parameters
    ----------
    data : bytes
        Exact source bytes, including any byte-order mark.
    text : str
        Decoded text without newline normalization.
    encoding : str
        Caller-selected decoding and downstream encoding name.
    lines : tuple of str
        Source lines retaining their individual line endings.
    sections : mapping of str to SWMMSection
        Read-only section index, keyed by uppercase names.
    newline : str
        First source newline style, or LF when the document has no newline.

    Notes
    -----
    Use ``from_bytes`` or ``read_document`` to construct a consistent document.
    Recognition includes arbitrary section names, not only EPA sections. This
    does not establish solver support. Duplicate section headers are rejected
    because an editor cannot safely address them through a single-name index.
    Original content belongs to this reader; editing and writing belong to SHMM.
    """

    data: bytes
    text: str
    encoding: str
    lines: tuple[str, ...]
    sections: Mapping[str, SWMMSection]
    newline: str

    @classmethod
    def from_bytes(cls, data: bytes, encoding: str = "utf-8") -> SWMMDocument:
        """Index an INP document while preserving the supplied source bytes.

        Parameters
        ----------
        data : bytes
            Input-file content.
        encoding : str, optional
            Explicit source encoding. No encoding guessing is performed.

        Returns
        -------
        SWMMDocument
            Immutable lexical document.

        Raises
        ------
        UnicodeDecodeError
            Input cannot be decoded with the requested encoding.
        ValueError
            A header is malformed, a section is repeated, or a structured
            data line contains an unmatched or ambiguous double quote.
        TypeError
            Input is not bytes.

        Notes
        -----
        Semicolons terminate data even within quotes, following EPA SWMM 5.2
        ``input.c/getTokens``. Backslashes are literal, including Windows paths.
        Requiring balanced, separated quoted values is stricter than the EPA
        scanner and prevents an editor from accepting ambiguous token spans.
        TITLE is prose and uses whitespace tokens without quote interpretation.
        """
        if not isinstance(data, bytes):
            raise TypeError("SWMM document input must be bytes")
        text = data.decode(encoding)
        lines = _source_lines(text)
        sections: dict[str, SWMMSection] = {}
        current_name: str | None = None
        header_line = 0
        records: list[SWMMRecord] = []

        for line_index, line in enumerate(lines):
            # A UTF-8 BOM decoded as utf-8 is retained in text and source bytes.
            header_text = line.removeprefix("\ufeff") if line_index == 0 else line
            match = _HEADER.fullmatch(header_text.rstrip("\r\n"))
            if match:
                name = match.group(1).upper()
                if name in sections or name == current_name:
                    raise ValueError(f"Duplicate section [{name}] at line {line_index + 1}")
                if current_name is not None:
                    sections[current_name] = SWMMSection(
                        current_name, header_line, line_index, tuple(records)
                    )
                current_name, header_line, records = name, line_index, []
                continue
            if header_text.lstrip().startswith("["):
                raise ValueError(f"Malformed section header at line {line_index + 1}")
            if current_name is not None:
                record = _read_record(line, line_index, prose=current_name == "TITLE")
                if record.tokens:
                    records.append(record)

        if current_name is not None:
            sections[current_name] = SWMMSection(
                current_name, header_line, len(lines), tuple(records)
            )
        newline_match = _NEWLINE.search(text)
        newline = newline_match.group() if newline_match else "\n"
        return cls(data, text, encoding, lines, MappingProxyType(sections), newline)

    def records(self, section: str) -> tuple[SWMMRecord, ...]:
        """Return lexical records for a section, or an empty tuple if absent.

        Parameters
        ----------
        section : str
            Case-insensitive section name, with or without brackets.

        Returns
        -------
        tuple of SWMMRecord
            Records in source order.
        """
        name = section.strip().strip("[]").upper()
        found = self.sections.get(name)
        return found.records if found is not None else ()


def read_document(path: str | Path, encoding: str = "utf-8") -> SWMMDocument:
    """Read and index an INP file without changing it.

    Parameters
    ----------
    path : str or pathlib.Path
        Existing input-file path.
    encoding : str, optional
        Explicit input text encoding.

    Returns
    -------
    SWMMDocument
        Read-only document retaining exact source bytes.

    Raises
    ------
    OSError
        The source cannot be read.
    UnicodeDecodeError
        Source bytes do not match the chosen encoding.
    ValueError
        Source contains duplicate/malformed headers or ambiguous quoted data.
    """
    return SWMMDocument.from_bytes(Path(path).read_bytes(), encoding=encoding)


def _source_lines(text: str) -> tuple[str, ...]:
    """Split only CR, LF, and CRLF, preserving each original line ending."""
    lines: list[str] = []
    start = 0
    for match in _NEWLINE.finditer(text):
        lines.append(text[start:match.end()])
        start = match.end()
    if start < len(text):
        lines.append(text[start:])
    return tuple(lines)


def _read_record(line: str, line_index: int, *, prose: bool = False) -> SWMMRecord:
    """Scan lexical values and spans without interpreting escape sequences."""
    # EPA truncates at the first semicolon before scanning quoted tokens.
    limit = line.find(";")
    if limit < 0:
        limit = len(line.rstrip("\r\n"))
    tokens: list[str] = []
    spans: list[tuple[int, int]] = []
    position = 0
    while position < limit:
        if line[position] in _SEPARATORS:
            position += 1
            continue
        start = position
        if line[position] == '"' and not prose:
            end_quote = line.find('"', position + 1, limit)
            if end_quote < 0:
                raise ValueError(f"Unmatched double quote at line {line_index + 1}")
            tokens.append(line[position + 1:end_quote])
            position = end_quote + 1
            if position < limit and line[position] not in _SEPARATORS:
                raise ValueError(f"Quoted token lacks separator at line {line_index + 1}")
        else:
            while position < limit and line[position] not in _SEPARATORS:
                position += 1
            tokens.append(line[start:position])
        spans.append((start, position))
    return SWMMRecord(line_index, tuple(tokens), tuple(spans))