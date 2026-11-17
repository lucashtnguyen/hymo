# hymo

- Last modified by: Lucas HT Nguyen
- Contact: [GitHub profile](https://github.com/lucashtnguyen)
- Date: 2026-11-13

## Summary

hymo reads hydraulic and hydrologic model files. The new `SWMMDocument` reader
retains exact INP bytes, comments, section order, individual line endings, and
lexical token locations. It supplies reading information to SHMM, which owns
model modifications and file writing. The existing table-based SWMM and LSPC
readers remain available with their existing names and behavior.

The new reader indexes every section name, including unknown/vendor sections.
It does not convert engineering values or units, infer coordinate systems,
validate hydraulic relationships, or claim full SWMM semantic coverage. A token
is text, not a verified physical quantity. Unknown sections remain original
source content; retaining them is not evidence that EPA SWMM supports them.

### Inputs, interpretation, and QA/QC

- Input: an existing INP path through `read_document`, or bytes through
  `SWMMDocument.from_bytes`; UTF-8 is the default, with an explicit encoding
  argument for other encodings. No source file is modified and no outputs
  are written by this reader.
- `document.data` contains exact input bytes. `document.text` and
  `document.lines` retain decoded text and original line endings.
- Sections have uppercase names and zero-based `header_line` and exclusive
  `end_line` indexes. Records have zero-based `line_index`, string `tokens`,
  and character `spans` covering each complete lexeme, including quotes.
- `document.records("CONDUITS")` returns records in source order; absent
  sections return an empty tuple. A read-only mapping and frozen records
  protect source information from accidental mutation.
- Duplicate sections, malformed headers, and ambiguous quotes fail with
  line-number diagnostics. Empty sections and files are valid lexical input.
- Semicolons start comments even inside quoted text, matching the EPA scanner.
  Windows backslashes remain literal. Quoted structured values must close
  and be separated; this is intentionally stricter than EPA's permissive
  tokenizer. TITLE is free-form prose rather than structured quoted data.
- Tests check exact source retention, quoted paths, character spans, newline
  variants, encodings/BOMs, unknown sections, immutability, invalid inputs,
  and dependency-free import. Legacy reader tests remain separate.

A human reviewer should inspect retained bytes and section boundaries against
an original INP, confirm the explicit encoding, and review all engineering
values/units and solver-specific sections separately. The reader is not a
hydraulic validation tool. It neither removes private identifiers nor anonymizes
geometry. No private project model is included in these lexical tests.

### Loading and temporal definitions

`read_loading(document)` interprets `[DWF]`, `[INFLOWS]`, `[RDII]`, `[PATTERNS]`
and `[TIMESERIES]` without editing or converting values. It returns typed rows
(`DryWeatherFlow`, `ExternalInflow`, `RDIIAssignment`), assembled multi-row
`TimePattern` and `TimeSeries` definitions (inline points and unread `FILE`
references), the declared `FLOW_UNITS` option and explicit interpretation
issues: malformed rows, wrong pattern lengths, duplicate definitions and missing
pattern/series references. Documented optional `[INFLOWS]` defaults are made
explicit, constituent names match case-insensitively (`Flow` and `FLOW`) with the
original spelling kept, and nothing is invented for a missing value. A row with
more tokens than the engine reads (for example a `[DWF]` row with empty quoted
pattern slots after the fourth pattern, or an `[INFLOWS]` row beyond the eighth
token) is still read, as SWMM 5.2 does; its extra tokens are kept in
`extra_tokens` and a non-empty extra token is listed in `notes`.
`record_counts` gives the raw data-row count per loading section so callers can
show that every row was read. Unit conversion, pattern normalization and
conservation checks belong to callers (see UMDEV `load_conservation`).

### SWMM version basis and deferred work

Lexical conventions were checked against EPA SWMM 5.2
[`input.c`, `getTokens`](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.2.4/src/solver/input.c).
The lexical reader does not rely on the sample model to enumerate allowed cards.
Named string-field interpretation is implemented for JUNCTIONS, CONDUITS,
XSECTIONS, and COORDINATES in `hymo/schemas.py`. Immutable `SectionSchema`
definitions specify field order, required counts, and native optional defaults.
`interpret_fields(section, record)` returns known named string values without
changing source records. Extra tokens remain retained in the raw record. This
conservative XSECTIONS contract requires all four geometry placeholders.
Unsupported named interpretation raises `STUB_SECTION_INTERPRETATION` explicitly.

Other card schemas, unit-aware interpretation, and version-specific validation require
additional implementation and reference fixtures. This is a documented scope
boundary rather than fabricated parser support. SHMM must assess edit support
and dependencies before changing any retained section.

### Ordered link map geometry

`read_vertices(document, object_id)` reads the interior `(x, y)` points from
VERTICES in source order. Repeated link IDs are legal and may be interleaved
with other links. Matching folds ASCII letters only. An absent link returns an
empty tuple; endpoint coordinates are separate COORDINATES records.

The reader checks every VERTICES row for exactly Link/Xcoord/Ycoord and finite
ASCII numeric literals. Invalid rows report one-based source lines. It retains
source bytes and never sorts, clips, deduplicates, converts units, infers a
coordinate system, calculates hydraulic lengths, edits, or writes geometry.
This contract follows EPA SWMM 5.2 User's Manual Appendix D,
[VERTICES section](https://www.epa.gov/system/files/documents/2022-04/swmm-users-manual-version-5.2.pdf).
Reviewers should verify inlet-to-outlet order and the source map's units and
datum. Tests use only synthetic coordinates and cover ordering, repeated IDs,
ASCII matching, invalid values, diagnostics, and exact source retention.
## Developer README

Version 0.2.1 adds the ordered read-only geometry API to the document and schema APIs introduced in 0.2.0. Python support remains >=3.11; the new reader is developed with Python 3.12.
`hymo/document.py` uses only the standard library. Installed package dependencies
still include pandas for the legacy table readers. `hymo/__init__.py` loads
legacy readers and the test entry point only when requested, so importing
`SWMMDocument` does not import pandas or pytest.

Create/select your development environment, install the local package with its
test dependencies (`python -m pip install -e ".[testing]"`), and run
`python -m pytest hymo/tests/test_document.py hymo/tests/test_schemas.py hymo/tests/test_geometry.py` for
focused lexical and interpretation contracts.
Run `python -m pytest hymo/tests` for all legacy and new reader tests. No new
CLI, environment variables, configuration files, or writing APIs are introduced.

In an edit-and-run Python script, import `read_document` from `hymo`, read an
INP `Path`, then inspect `document.records("CONDUITS")`. `SWMMRecord` and
`SWMMSection` are public immutable types for downstream libraries. Exact byte
preservation is checked through `document.data`; downstream serialization must
retain the chosen encoding and original source conventions.

Legacy public names are `SWMMReportFile`, `SWMMInpFile`, `SWMMInterfaceFile`,
`LSPCResultsFile`, `LSPCInpFile`, and `test`. Missing pandas affects requested
legacy readers, not the new lexical API. Decode errors require the caller to
supply the correct encoding. Rejecting repeated sections is intentional because
an editor needs an unambiguous section address.

### Existing table-reader examples
hymo: A Hydro Model reader.

The `BaseReader` class of hymo is an extensible framework to
several different card based model input and output files.


`hymo` merges `swmmreport` and `lspcreport`.
`swmmreport` was previously at (https://github.com/lucashtnguyen/swmmreport)
`lspcreport` was previously at (https://github.com/lucashtnguyen/lspcreport)

# Reading SWMM Based Files

Use the following classes to load SWMM's input and report file: 
```python
import hymo

inp = hymo.SWMMInpFile('example.inp')
rpt = hymo.SWMMReportFile('example.rpt')
```

Most cards in SWMM's input file are supported as class methods, e.g.:
```python
inp.conduits.head()
```
```
Name	Inlet_Node	Outlet_Node	Length	Manning_N	Inlet_Offset	Outlet_Offset	Init_Flow	Max_Flow
135524	18H3-004C	18H3-014C	445.0	0.013	448.3	447.7	0	0.0
135524a	18H3-014C	18H3-605C	675.0	0.013	447.7	446.6	0	0.0
135525	18H1-366C	18H4-105C	280.0	0.013	449.32	448.88	0	0.0
135525a	18H4-105C	18H3-004C	455.0	0.013	448.88	448.3	0	0.0
135527a	18H1-143C	18H1-366C	510.0	0.013	450.01	449.32	0	0.0
```

All cards in the report file are supported, e.g.:
```python
rpt.node_inflow_results.head()
```
```
Node	Type	Maximum_Lateral_Inflow_CFS	Maximum_Total_Inflow_CFS	Time_of_Max_Occurrence_days	Time_of_Max_Occurrence_hours	Lateral_Inflow_Volume_mgals	Total_Inflow_Volume_mgals	Flow_Balance_Error_Percent	flag
13S	JUNCTION	0.0	0.81	0	14:32	0.0	0.479	0.034	
14S	JUNCTION	0.0	0.81	0	14:32	0.0	0.479	0.013	
17H4-0238D	JUNCTION	0.0	102.7	0	04:32	0.0	18.0	0.009	
17J4-049C	JUNCTION	0.0	9.31	0	05:51	0.0	0.952	0.073	
17K3-047C	JUNCTION	2.32	17.39	0	05:51	0.22	1.65	-0.068	

```

[![Build Status](https://travis-ci.org/lucashtnguyen/hymo.svg?branch=master)](https://travis-ci.org/lucashtnguyen/hymo)
[![Coverage Status](https://coveralls.io/repos/lucashtnguyen/hymo/badge.svg?branch=master)](https://coveralls.io/r/lucashtnguyen/hymo?branch=master)