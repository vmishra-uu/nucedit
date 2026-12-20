"""Data model shared by output parsers, the Output Inspector and the plot widget."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional, Union


@dataclass
class Series:
    label: str
    xs: list
    ys: list
    errs: Optional[list] = None      # absolute 1-sigma errors (same length as ys)
    kind: str = "line"               # line | step | bar | points
    categories: Optional[list] = None  # bar labels


@dataclass
class PlotData:
    series: list
    xlabel: str = ""
    ylabel: str = ""
    logx: bool = False
    logy: bool = False
    title: str = ""


@dataclass
class Dim:
    """A selector shown above the plot. options may depend on the current selection."""
    name: str
    options: Union[list, Callable]   # list[str] or f(selection) -> list[str]
    default: Union[str, list, None] = None
    multi: bool = False


@dataclass
class Inspection:
    kind: str                                   # e.g. "Serpent results (_res.m)"
    summary: list = field(default_factory=list)  # [(label, value_text, line or None)]
    outline: dict = field(default_factory=dict)  # group -> [(name, detail, line)]
    dims: list = field(default_factory=list)     # [Dim]
    plot: Optional[Callable] = None               # f(selection: dict) -> PlotData | None
    table: Optional[Callable] = None              # f(selection) -> (headers, rows) for CSV / table view
    notes: list = field(default_factory=list)     # warnings / remarks [(level, text, line)]


def fmt_num(v) -> str:
    if v is None:
        return "—"
    if v == 0:
        return "0"
    return f"{v:.6g}" if 1e-3 <= abs(v) < 1e6 else f"{v:.4e}"


def fmt_val(v, err_rel=None, unit=""):
    s = fmt_num(v)
    if v is not None and err_rel:
        s += f" ± {err_rel * 100:.2g} %"
    return s + (f" {unit}" if unit else "")


def keff_text(v, rel):
    """1.30254 ± 69 pcm"""
    if v is None:
        return "—"
    if rel is None:
        return f"{v:.5f}"
    return f"{v:.5f} ± {rel * v * 1e5:.0f} pcm"
