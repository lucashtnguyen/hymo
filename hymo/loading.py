"""Interpret SWMM loading and temporal-definition sections without editing.

Author: Lucas HT Nguyen
Contact: https://github.com/lucashtnguyen
Date: 2026-11-13
Manually maintained. Quantities remain source strings; SHMM owns edits and
UMDEV owns engineering conservation checks built on these interpretations.

Notes
-----
Field order follows EPA SWMM 5.2 input-file conventions for ``[DWF]``,
``[INFLOWS]``, ``[RDII]``, ``[PATTERNS]`` and ``[TIMESERIES]``. Constituent
names are matched ASCII case-insensitively, so ``Flow`` and ``FLOW`` both
identify the flow constituent while the original spelling is retained.
Malformed rows are reported as issues instead of being guessed.

Rows are kept exactly when the engine applies them. SWMM 5.2 reads the first
seven ``[DWF]`` tokens (node, constituent, average, four pattern slots), the
first eight ``[INFLOWS]`` tokens and the first three ``[RDII]`` tokens of a row
and ignores any further token, so a row with extra tokens is still a typed row.
Its extra tokens are kept in ``extra_tokens``; an empty extra token (for example
``""`` written by some GUIs) is silent and a non-empty one is reported in
``LoadingInventory.notes``. Only a row with too few tokens is an issue and is
left out of the typed rows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

from .document import SWMMDocument, SWMMRecord

PATTERN_LENGTHS: Mapping[str, int] = MappingProxyType({"MONTHLY": 12, "DAILY": 7, "HOURLY": 24, "WEEKEND": 24})
"""Number of multipliers SWMM requires for each time-pattern type."""

INFLOW_DEFAULTS: Mapping[str, str] = MappingProxyType({"type": "FLOW", "units_factor": "1.0", "scale_factor": "1.0",
                                                       "baseline": "0", "baseline_pattern": ""})
"""Documented absent optional ``[INFLOWS]`` values for the FLOW constituent."""

ENGINE_TOKEN_LIMITS: Mapping[str, tuple[int, int]] = MappingProxyType({"DWF": (3, 7), "INFLOWS": (3, 8), "RDII": (3, 3)})
"""(minimum, last read) token counts per loading section; later tokens are ignored by SWMM 5.2."""


def _key(value: str) -> str:
    """Fold SWMM identifiers ASCII case-insensitively."""
    return value.upper()


@dataclass(frozen=True, slots=True)
class DryWeatherFlow:
    """One ``[DWF]`` row: node, constituent, average value and up to four patterns."""

    node: str
    constituent: str
    average: str
    patterns: tuple[str, ...]
    line_index: int
    tokens: tuple[str, ...]
    extra_tokens: tuple[str, ...] = ()

    @property
    def is_flow(self) -> bool:
        """True for the FLOW constituent under case-insensitive matching."""
        return _key(self.constituent) == "FLOW"


@dataclass(frozen=True, slots=True)
class ExternalInflow:
    """One ``[INFLOWS]`` row with documented optional defaults made explicit.

    Notes
    -----
    SWMM evaluates ``q(t) = units_factor * (scale_factor * TS(t) + baseline * pattern(t))``.
    An empty ``timeseries`` token means the series term is inactive.
    """

    node: str
    constituent: str
    timeseries: str
    type: str
    units_factor: str
    scale_factor: str
    baseline: str
    baseline_pattern: str
    line_index: int
    tokens: tuple[str, ...]
    extra_tokens: tuple[str, ...] = ()

    @property
    def is_flow(self) -> bool:
        """True for the FLOW constituent under case-insensitive matching."""
        return _key(self.constituent) == "FLOW"


@dataclass(frozen=True, slots=True)
class RDIIAssignment:
    """One ``[RDII]`` row: node, unit-hydrograph group and sewershed area."""

    node: str
    unit_hydrograph: str
    sewer_area: str
    line_index: int
    tokens: tuple[str, ...]
    extra_tokens: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class TimePattern:
    """A complete named pattern assembled from its header and continuation rows."""

    name: str
    type: str
    multipliers: tuple[str, ...]
    line_indexes: tuple[int, ...]

    @property
    def expected_length(self) -> int | None:
        """Required multiplier count for a recognized type, otherwise None."""
        return PATTERN_LENGTHS.get(_key(self.type))


@dataclass(frozen=True, slots=True)
class TimeSeries:
    """A named inline or external time series.

    ``points`` holds ``(date, time, value)`` strings; ``date`` is empty when the
    series uses elapsed or same-day clock times. ``file`` is set for FILE forms,
    whose content is never read here.
    """

    name: str
    points: tuple[tuple[str, str, str], ...]
    file: str | None
    line_indexes: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class LoadingInventory:
    """Interpreted loading sections plus explicit, non-fatal interpretation issues."""

    dwf: tuple[DryWeatherFlow, ...]
    inflows: tuple[ExternalInflow, ...]
    rdii: tuple[RDIIAssignment, ...]
    patterns: Mapping[str, TimePattern]
    timeseries: Mapping[str, TimeSeries]
    flow_units: str | None
    issues: tuple[str, ...] = field(default_factory=tuple)
    notes: tuple[str, ...] = field(default_factory=tuple)
    record_counts: Mapping[str, int] = field(default_factory=lambda: MappingProxyType({}))
    """Raw non-comment record count per loading section, read or not."""

    def pattern(self, name: str) -> TimePattern | None:
        """Return a pattern by case-insensitive name."""
        return self.patterns.get(_key(name)) if name else None

    def series(self, name: str) -> TimeSeries | None:
        """Return a time series by case-insensitive name."""
        return self.timeseries.get(_key(name)) if name else None


def _is_date(token: str) -> bool:
    """SWMM dates contain slashes (month/day/year); times never do."""
    return "/" in token


def _read_patterns(records: tuple[SWMMRecord, ...], issues: list[str]) -> dict[str, TimePattern]:
    """Assemble multi-row pattern blocks; a type token starts a new definition."""
    blocks: dict[str, dict] = {}
    order: list[str] = []
    for record in records:
        name, rest = record.tokens[0], list(record.tokens[1:])
        key = _key(name)
        if rest and _key(rest[0]) in PATTERN_LENGTHS:
            if key in blocks:
                issues.append(f"PATTERNS:{name}:duplicate_definition_line_{record.line_index + 1}")
                continue
            blocks[key] = {"name": name, "type": _key(rest[0]), "values": rest[1:], "lines": [record.line_index]}
            order.append(key)
        elif key in blocks:
            blocks[key]["values"].extend(rest)
            blocks[key]["lines"].append(record.line_index)
        else:
            issues.append(f"PATTERNS:{name}:missing_or_unknown_type_line_{record.line_index + 1}")
    result = {}
    for key in order:
        block = blocks[key]
        pattern = TimePattern(block["name"], block["type"], tuple(block["values"]), tuple(block["lines"]))
        if len(pattern.multipliers) != pattern.expected_length:
            issues.append(f"PATTERNS:{pattern.name}:expected_{pattern.expected_length}_multipliers_found_{len(pattern.multipliers)}")
        result[key] = pattern
    return result


def _read_timeseries(records: tuple[SWMMRecord, ...], issues: list[str]) -> dict[str, TimeSeries]:
    """Read inline (date) time value pairs and FILE references without file I/O."""
    blocks: dict[str, dict] = {}
    for record in records:
        name, rest = record.tokens[0], list(record.tokens[1:])
        block = blocks.setdefault(_key(name), {"name": name, "points": [], "file": None, "lines": []})
        block["lines"].append(record.line_index)
        if rest and _key(rest[0]) == "FILE":
            if len(rest) != 2 or block["points"] or block["file"] is not None:
                issues.append(f"TIMESERIES:{name}:ambiguous_file_reference_line_{record.line_index + 1}")
            block["file"] = rest[1] if len(rest) > 1 else ""
            continue
        if block["file"] is not None:
            issues.append(f"TIMESERIES:{name}:inline_values_after_file_line_{record.line_index + 1}")
            continue
        date = ""
        if rest and _is_date(rest[0]):
            date, rest = rest[0], rest[1:]
        elif block["points"]:
            date = block["points"][-1][0]  # A date carries forward until restated.
        if not rest or len(rest) % 2:
            issues.append(f"TIMESERIES:{name}:unpaired_time_value_line_{record.line_index + 1}")
            continue
        for index in range(0, len(rest), 2):
            if _is_date(rest[index]):
                issues.append(f"TIMESERIES:{name}:unexpected_date_in_pair_line_{record.line_index + 1}")
                break
            block["points"].append((date, rest[index], rest[index + 1]))
    return {key: TimeSeries(b["name"], tuple(b["points"]), b["file"], tuple(b["lines"])) for key, b in blocks.items()}


def read_loading(document: SWMMDocument) -> LoadingInventory:
    """Interpret native loading rows and their temporal definitions.

    Parameters
    ----------
    document : SWMMDocument
        Immutable lexical document; it is not modified.

    Returns
    -------
    LoadingInventory
        DWF/INFLOWS/RDII rows, assembled PATTERNS/TIMESERIES definitions, the
        declared FLOW_UNITS option and interpretation issues.

    Notes
    -----
    Values remain source strings in model units. No unit conversion, pattern
    normalization, interpolation or engineering acceptance occurs here; those
    belong to downstream preparation and QA. Missing references are not
    resolved or invented. Rows with too few required fields are listed as
    issues and omitted from the typed collections. Tokens after the last one
    SWMM 5.2 reads are ignored by the engine; the row is kept, the extra tokens
    are retained in ``extra_tokens`` and a non-empty extra token is listed in
    ``notes``. ``record_counts`` gives the raw record count per section so a
    caller can compare it with the typed row count.
    """
    issues: list[str] = []
    notes: list[str] = []
    dwf, inflows, rdii = [], [], []

    def engine_tokens(section: str, record: SWMMRecord) -> tuple[tuple[str, ...], tuple[str, ...]] | None:
        minimum, last = ENGINE_TOKEN_LIMITS[section]
        tokens = record.tokens
        if len(tokens) < minimum:
            issues.append(f"{section}:{tokens[0]}:unsupported_field_count_line_{record.line_index + 1}")
            return None
        extra = tuple(tokens[last:])
        if any(token for token in extra):
            notes.append(f"{section}:{tokens[0]}:ignored_extra_tokens_line_{record.line_index + 1}:"
                         + " ".join(repr(token) for token in extra))
        return tuple(tokens[:last]), extra

    for record in document.records("DWF"):
        read = engine_tokens("DWF", record)
        if read is None:
            continue
        tokens, extra = read
        dwf.append(DryWeatherFlow(tokens[0], tokens[1], tokens[2], tuple(tokens[3:]), record.line_index,
                                  record.tokens, extra))
    for record in document.records("INFLOWS"):
        read = engine_tokens("INFLOWS", record)
        if read is None:
            continue
        tokens, extra = read
        values = dict(INFLOW_DEFAULTS)
        if _key(tokens[1]) != "FLOW":
            values["type"] = "CONCEN"  # SWMM default type for a pollutant constituent.
        values.update(zip(("type", "units_factor", "scale_factor", "baseline", "baseline_pattern"), tokens[3:]))
        inflows.append(ExternalInflow(tokens[0], tokens[1], tokens[2], values["type"], values["units_factor"],
                                      values["scale_factor"], values["baseline"], values["baseline_pattern"],
                                      record.line_index, record.tokens, extra))
    for record in document.records("RDII"):
        read = engine_tokens("RDII", record)
        if read is None:
            continue
        tokens, extra = read
        rdii.append(RDIIAssignment(tokens[0], tokens[1], tokens[2], record.line_index, record.tokens, extra))
    record_counts = {section: len(document.records(section)) for section in ("DWF", "INFLOWS", "RDII")}
    patterns = _read_patterns(document.records("PATTERNS"), issues)
    series = _read_timeseries(document.records("TIMESERIES"), issues)
    units = [r.tokens for r in document.records("OPTIONS") if _key(r.tokens[0]) == "FLOW_UNITS"]
    if len(units) > 1:
        issues.append("OPTIONS:FLOW_UNITS:duplicate")
    flow_units = _key(units[0][1]) if len(units) == 1 and len(units[0]) == 2 else None
    for row in dwf:
        for name in row.patterns:
            if name and _key(name) not in patterns:
                issues.append(f"DWF:{row.node}:missing_pattern_{name}")
    for row in inflows:
        if row.timeseries and _key(row.timeseries) not in series:
            issues.append(f"INFLOWS:{row.node}:missing_timeseries_{row.timeseries}")
        if row.baseline_pattern and _key(row.baseline_pattern) not in patterns:
            issues.append(f"INFLOWS:{row.node}:missing_pattern_{row.baseline_pattern}")
    return LoadingInventory(tuple(dwf), tuple(inflows), tuple(rdii), MappingProxyType(patterns),
                            MappingProxyType(series), flow_units, tuple(issues), tuple(notes),
                            MappingProxyType(record_counts))
