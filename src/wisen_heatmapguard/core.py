"""Public comparison entry points."""

from __future__ import annotations

import math
import numbers
from collections.abc import Iterable, Mapping
from dataclasses import replace
from typing import Any

from matplotlib.axes import Axes
from matplotlib.figure import FigureBase

from . import compare as _compare
from .inspect import HEATMAP_TYPES, HeatmapLookupError, _Context, _Entry, _inspect, find_heatmaps
from .reports import (
    DIFFERENCE_CODES,
    INCOMPLETE_CODES,
    HeatmapIssue,
    HeatmapReport,
    IssueCode,
    Severity,
    Status,
)

#: Check names accepted by ``compare=``, in the order they run.
CHECKS: tuple[str, ...] = ("limits", "normalization", "colormap", "colorbar")


class HeatmapConsistencyError(AssertionError):
    """Raised by :func:`assert_heatmaps_consistent`. ``report`` holds the full result."""

    def __init__(self, report: Any) -> None:
        super().__init__(report.format())
        self.report = report


def check_heatmaps(
    heatmaps: Any,
    compare: str | Iterable[str] | None = None,
    *,
    rtol: float = 1e-9,
    atol: float = 0.0,
) -> HeatmapReport:
    """Compare the color-scale settings of heatmaps meant to be read together.

    ``heatmaps`` is a sequence (or NumPy array, as from ``plt.subplots``) of axes
    or heatmap artists, a single axes, or a figure, in which case every heatmap
    on it is used and colorbar axes are skipped. ``compare`` selects checks from
    ``"limits"``, ``"normalization"``, ``"colormap"`` and ``"colorbar"``; all run by
    default. ``rtol`` and ``atol`` set the tolerance for numeric settings, as in
    :func:`math.isclose`.

    Nothing about the heatmaps or the figure is changed.
    """
    checks = _validate_compare(compare)
    rtol, atol = _validate_tolerance("rtol", rtol), _validate_tolerance("atol", atol)
    targets = _targets(heatmaps)
    if not targets and not isinstance(heatmaps, FigureBase):
        raise ValueError("check_heatmaps() needs at least one axes or heatmap artist")
    return _run(targets, checks, rtol, atol, None)


def assert_heatmaps_consistent(
    heatmaps: Any,
    compare: str | Iterable[str] | None = None,
    *,
    rtol: float = 1e-9,
    atol: float = 0.0,
    allow_incomplete: bool = False,
) -> HeatmapReport:
    """Like :func:`check_heatmaps`, but raise unless the status is ``CONSISTENT``.

    With ``allow_incomplete=True`` an ``INCOMPLETE`` status also passes. Useful in
    tests and CI. Raises :class:`HeatmapConsistencyError`, an ``AssertionError``.
    """
    report = check_heatmaps(heatmaps, compare, rtol=rtol, atol=atol)
    passing = {Status.CONSISTENT} | ({Status.INCOMPLETE} if allow_incomplete else set())
    if report.status not in passing:
        raise HeatmapConsistencyError(report)
    return report


def _validate_compare(compare: Any) -> tuple[str, ...]:
    if compare is None:
        return CHECKS
    if isinstance(compare, str):
        compare = [compare]
    if not isinstance(compare, Iterable):
        raise TypeError(f"compare must be a check name or a list of them, got {type(compare).__name__}")
    names = list(compare)
    for name in names:
        if not isinstance(name, str):
            raise TypeError(f"compare entries must be strings, got {type(name).__name__}")
    unknown = sorted(set(names) - set(CHECKS))
    if unknown:
        raise ValueError(f"unknown check(s) {', '.join(map(repr, unknown))}; choose from {', '.join(CHECKS)}")
    if not names:
        raise ValueError(f"compare must name at least one check: {', '.join(CHECKS)}")
    return tuple(c for c in CHECKS if c in names)


def _validate_tolerance(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError(f"{name} must be a number, got {type(value).__name__}")
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite number >= 0, got {value}")
    return value


def _targets(heatmaps: Any) -> list[Any]:
    """Flatten the accepted input forms into a list of axes and artists."""
    if isinstance(heatmaps, FigureBase):
        targets = []
        for artist in find_heatmaps(heatmaps):
            ax = artist.axes
            if not any(t is ax for t in targets):
                targets.append(ax)
        return targets
    if isinstance(heatmaps, (Axes, *HEATMAP_TYPES)):
        return [heatmaps]
    if isinstance(heatmaps, Mapping):
        raise TypeError("check_heatmaps() takes a sequence; use check_groups() for a mapping of groups")
    if isinstance(heatmaps, (str, bytes)) or not isinstance(heatmaps, Iterable):
        raise TypeError(
            "heatmaps must be a figure, an axes, a heatmap artist or a sequence of them, "
            f"got {type(heatmaps).__name__}"
        )
    flat = heatmaps.flat if hasattr(heatmaps, "flat") and hasattr(heatmaps, "ndim") else heatmaps
    targets = list(flat)
    for position, target in enumerate(targets):
        if not isinstance(target, (Axes, *HEATMAP_TYPES)):
            raise TypeError(
                f"item {position} must be a Matplotlib Axes or heatmap artist, got {type(target).__name__}"
            )
    return targets


def _run(
    targets: list[Any], checks: tuple[str, ...], rtol: float, atol: float, group: str | None
) -> HeatmapReport:
    ctx = _Context()
    entries: list[_Entry] = []
    issues: list[HeatmapIssue] = []
    for index, target in enumerate(targets):
        try:
            entries.append(_inspect(target, None, index, ctx))
        except HeatmapLookupError as error:
            issues.append(
                HeatmapIssue(
                    code=error.code,
                    severity=Severity.ERROR,
                    heatmap_indices=(index,),
                    property_name="heatmap",
                    message=str(error),
                    recommendation="Select axes that each hold one supported heatmap, or pass "
                    "the heatmap artists themselves.",
                    details=(f"Heatmap {index + 1}",),
                )
            )
    if len(entries) < 2:
        found = "No heatmap was" if not entries else "Only one heatmap was"
        issues.append(
            HeatmapIssue(
                code=IssueCode.INSUFFICIENT_HEATMAPS,
                severity=Severity.INFO,
                heatmap_indices=tuple(e.info.index for e in entries),
                property_name="heatmap",
                message=f"{found} available, so nothing was compared. At least two are needed.",
                recommendation="Pass two or more heatmaps that are meant to be read together.",
            )
        )
    else:
        issues += _compare_entries(entries, checks, rtol, atol, ctx)
    if group is not None:
        issues = [replace(i, group=group) for i in issues]
    status = _status(len(entries), issues)
    return HeatmapReport(
        status=status,
        heatmaps_checked=len(entries),
        checks_performed=checks,
        issues=tuple(issues),
        summary=_summary(status, len(entries), checks, issues),
        heatmaps=tuple(e.info for e in entries),
        group=group,
    )


def _compare_entries(
    entries: list[_Entry], checks: tuple[str, ...], rtol: float, atol: float, ctx: _Context
) -> list[HeatmapIssue]:
    issues: list[HeatmapIssue] = []
    if "limits" in checks:
        issues += _compare.check_limits(entries, rtol, atol)
    if "normalization" in checks:
        issues += _compare.check_normalization(entries, rtol, atol, skip_range="limits" in checks)
    if "colormap" in checks:
        issues += _compare.check_colormap(entries, ctx.registry)
    if "colorbar" in checks:
        issues += _compare.check_colorbar(entries)
    return issues


def _status(count: int, issues: list[HeatmapIssue]) -> Status:
    """Precedence: NOT_COMPARABLE, then DIFFERENCES_FOUND, INCOMPLETE, CONSISTENT."""
    if count < 2:
        return Status.NOT_COMPARABLE
    codes = {i.code for i in issues}
    if codes & DIFFERENCE_CODES:
        return Status.DIFFERENCES_FOUND
    if codes & INCOMPLETE_CODES:
        return Status.INCOMPLETE
    return Status.CONSISTENT


def _summary(status: Status, count: int, checks: tuple[str, ...], issues: list[HeatmapIssue]) -> str:
    noun = "heatmap" if count == 1 else "heatmaps"
    head = f"{count} {noun} checked ({', '.join(checks)})"
    differences = [i.code.value for i in issues if i.code in DIFFERENCE_CODES]
    unchecked = list(dict.fromkeys(i.code.value for i in issues if i.code in INCOMPLETE_CODES))
    if status is Status.NOT_COMPARABLE:
        text = f"{head}: not comparable, at least two heatmaps are needed."
    elif status is Status.DIFFERENCES_FOUND:
        word = "difference" if len(differences) == 1 else "differences"
        text = f"{head}: {len(differences)} {word} found ({', '.join(differences)})."
    elif status is Status.INCOMPLETE:
        text = f"{head}: no differences found, but some properties could not be checked."
    else:
        text = f"{head}: no differences found."
    if unchecked and status is not Status.INCOMPLETE:
        text += f" Not fully checked: {', '.join(unchecked)}."
    elif unchecked:
        text += f" ({', '.join(unchecked)})"
    return text
