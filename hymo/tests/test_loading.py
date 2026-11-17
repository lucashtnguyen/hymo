"""Verify loading-section interpretation on synthetic SWMM text.

Author: Lucas HT Nguyen
Contact: https://github.com/lucashtnguyen
Date: 2026-11-13
Fictional records only; no model files are read or written.
"""

from hymo import SWMMDocument, read_loading

SOURCE = """[OPTIONS]
FLOW_UNITS MGD
[DWF]
N1 FLOW 0.25 M D H W
N2 Flow .1 "" "" H
N3 TSS 12
[INFLOWS]
N1 FLOW "" FLOW 1.0 1.0 0.5 H
N2 Flow TS1
N3 TSS TS1 CONCEN 1 2 3
[RDII]
N4 UH1 10.5
[PATTERNS]
M MONTHLY 1 1 1 1 1 1 1 1 1 1 1 1
D DAILY 1 1 1 1 1 1.5 0.5
H HOURLY .5 .5 .5 .5 .5 .5 1 1 1 1 1 1
H 1.5 1.5 1.5 1.5 1.5 1.5 1 1 1 1 1 1
W WEEKEND 1 1 1
[TIMESERIES]
TS1 01/01/2025 0:00 1 6:00 2
TS1 12:00 3
TS2 FILE "external series.dat"
TS3 0 1 1.5 2
"""


def test_rows_defaults_patterns_and_series() -> None:
    """Defaults are explicit, mixed-case Flow is recognized and spelling kept."""
    data = SOURCE.encode()
    document = SWMMDocument.from_bytes(data)
    inventory = read_loading(document)
    assert inventory.flow_units == "MGD"
    assert [row.node for row in inventory.dwf] == ["N1", "N2", "N3"]
    assert inventory.dwf[1].is_flow and inventory.dwf[1].constituent == "Flow"
    assert inventory.dwf[1].patterns == ("", "", "H")
    assert not inventory.dwf[2].is_flow
    constant, series, pollutant = inventory.inflows
    assert (constant.timeseries, constant.baseline, constant.baseline_pattern) == ("", "0.5", "H")
    assert (series.type, series.units_factor, series.scale_factor, series.baseline) == ("FLOW", "1.0", "1.0", "0")
    assert pollutant.type == "CONCEN" and not pollutant.is_flow
    assert inventory.rdii[0].sewer_area == "10.5"
    hourly = inventory.pattern("h")
    assert hourly.type == "HOURLY" and len(hourly.multipliers) == 24 and len(hourly.line_indexes) == 2
    assert inventory.series("ts1").points == (("01/01/2025", "0:00", "1"), ("01/01/2025", "6:00", "2"),
                                              ("01/01/2025", "12:00", "3"))
    assert inventory.series("TS2").file == "external series.dat" and inventory.series("TS2").points == ()
    assert inventory.series("TS3").points == (("", "0", "1"), ("", "1.5", "2"))
    assert inventory.issues == ("PATTERNS:W:expected_24_multipliers_found_3",)
    assert document.data == data


def test_missing_definitions_and_malformed_rows_are_issues_not_guesses() -> None:
    """Absent references and short rows are reported; nothing is invented."""
    document = SWMMDocument.from_bytes(
        b"[DWF]\nA FLOW\nB FLOW 1 NOPE\n[INFLOWS]\nC FLOW MISSING\n[PATTERNS]\nX 1 2 3\n"
        b"[TIMESERIES]\nT 1\nF FILE a.dat\nF 0 1\n")
    inventory = read_loading(document)
    assert [row.node for row in inventory.dwf] == ["B"]
    assert inventory.flow_units is None
    assert set(inventory.issues) == {
        "DWF:A:unsupported_field_count_line_2", "PATTERNS:X:missing_or_unknown_type_line_7",
        "TIMESERIES:T:unpaired_time_value_line_9", "TIMESERIES:F:inline_values_after_file_line_11",
        "DWF:B:missing_pattern_NOPE", "INFLOWS:C:missing_timeseries_MISSING"}


def test_rows_with_tokens_beyond_the_engine_fields_are_kept() -> None:
    """SWMM 5.2 ignores tokens after the 7th DWF, 8th INFLOWS and 3rd RDII field; the rows still apply."""
    document = SWMMDocument.from_bytes(
        b"[DWF]\nA FLOW 1.0 H D \"\" \"\" \"\"\nB FLOW 0.5 H \"\" \"\" \"\" X1\n"
        b"[INFLOWS]\nC FLOW \"\" FLOW 1 1 2 H \"\"\nD FLOW \"\" FLOW 1 1 2 H Y\n"
        b"[RDII]\nE UH 1.5 Z\n"
        b"[PATTERNS]\nH HOURLY 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1\nD DAILY 1 1 1 1 1 1 1\n")
    inventory = read_loading(document)
    assert [row.node for row in inventory.dwf] == ["A", "B"]
    assert inventory.dwf[0].patterns == ("H", "D", "", "") and inventory.dwf[0].extra_tokens == ("",)
    assert inventory.dwf[0].tokens[-1] == "" and len(inventory.dwf[0].tokens) == 8
    assert inventory.dwf[1].extra_tokens == ("X1",)
    assert [row.node for row in inventory.inflows] == ["C", "D"]
    assert inventory.inflows[0].baseline_pattern == "H" and inventory.inflows[1].extra_tokens == ("Y",)
    assert inventory.rdii[0].sewer_area == "1.5" and inventory.rdii[0].extra_tokens == ("Z",)
    assert inventory.issues == ()
    assert inventory.notes == ("DWF:B:ignored_extra_tokens_line_3:'X1'", "INFLOWS:D:ignored_extra_tokens_line_6:'Y'",
                               "RDII:E:ignored_extra_tokens_line_8:'Z'")
    assert dict(inventory.record_counts) == {"DWF": 2, "INFLOWS": 2, "RDII": 1}


def test_record_counts_include_rows_that_are_not_read() -> None:
    inventory = read_loading(SWMMDocument.from_bytes(b"[DWF]\nA FLOW\nB FLOW 1\n[RDII]\nC UH\n"))
    assert dict(inventory.record_counts) == {"DWF": 2, "INFLOWS": 0, "RDII": 1}
    assert len(inventory.dwf) == 1 and inventory.rdii == ()
    assert set(inventory.issues) == {"DWF:A:unsupported_field_count_line_2", "RDII:C:unsupported_field_count_line_5"}
