"""Public hymo readers, with optional legacy dependencies loaded on demand.

Last modified by: Lucas HT Nguyen
Contact: https://github.com/lucashtnguyen
Date: 2026-11-13
"""

from importlib import import_module
from typing import Any

from .document import SWMMDocument, SWMMRecord, SWMMSection, read_document
from .geometry import read_vertices
from .schemas import SECTION_SCHEMAS, SectionSchema, interpret_fields
from .loading import (DryWeatherFlow, ExternalInflow, LoadingInventory, RDIIAssignment,
                      TimePattern, TimeSeries, read_loading)

_LEGACY_READERS = {
    "SWMMReportFile": ".swmmreport",
    "SWMMInpFile": ".swmminp",
    "SWMMInterfaceFile": ".swmminterface",
    "LSPCResultsFile": ".lspcreport",
    "LSPCInpFile": ".lspcinp",
    "test": ".tests",
}

__all__ = [
    "SWMMDocument", "SWMMRecord", "SWMMSection", "read_document",
    "SECTION_SCHEMAS", "SectionSchema", "interpret_fields", "read_vertices",
    "read_loading", "LoadingInventory", "DryWeatherFlow", "ExternalInflow", "RDIIAssignment",
    "TimePattern", "TimeSeries",
    *_LEGACY_READERS,
]


def __getattr__(name: str) -> Any:
    """Load a legacy reader or test entry point only when requested.

    Parameters
    ----------
    name : str
        Public attribute name.

    Returns
    -------
    object
        Legacy class or test function.

    Raises
    ------
    AttributeError
        Requested name is not part of the public interface.
    """
    module = _LEGACY_READERS.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(module, __name__), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    """Return available public names, including lazily loaded legacy readers."""
    return sorted(set(globals()) | set(__all__))