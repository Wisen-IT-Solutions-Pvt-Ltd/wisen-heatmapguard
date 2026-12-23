"""Compare heatmaps within explicitly named groups."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from matplotlib.figure import FigureBase

from .core import _run, _targets, _validate_compare, _validate_tolerance
from .reports import HeatmapGroupReport, HeatmapIssue, HeatmapReport, IssueCode, Severity, Status


def check_groups(
    groups: Mapping[str, Any],
    compare: str | Iterable[str] | None = None,
    *,
    rtol: float = 1e-9,
    atol: float = 0.0,
) -> HeatmapGroupReport:
    """Run :func:`~wisen_heatmapguard.check_heatmaps` separately inside each group.

    ``groups`` maps a group name to the heatmaps of that group, in any form that
    ``check_heatmaps`` accepts. Heatmaps in different groups are never compared
    with each other. Group order is kept.
    """
    if not isinstance(groups, Mapping):
        raise TypeError(f"groups must be a mapping of group name to heatmaps, got {type(groups).__name__}")
    if not groups:
        raise ValueError("check_groups() needs at least one group")
    checks = _validate_compare(compare)
    rtol, atol = _validate_tolerance("rtol", rtol), _validate_tolerance("atol", atol)
    for name in groups:
        if not isinstance(name, str) or not name:
            raise TypeError(f"group names must be non-empty strings, got {name!r}")
    # Validate every group before inspecting any, so a bad argument fails early.
    targets = {name: _targets(members) for name, members in groups.items()}
    reports = {}
    for name, members in targets.items():
        if members:
            reports[name] = _run(members, checks, rtol, atol, name)
        else:
            reports[name] = _empty_group(name, checks, isinstance(groups[name], FigureBase))
    status = _group_status(list(reports.values()))
    return HeatmapGroupReport(
        status=status,
        groups=reports,
        checks_performed=checks,
        summary=_group_summary(status, reports),
    )


def _empty_group(name: str, checks: tuple[str, ...], figure: bool) -> HeatmapReport:
    where = "The figure for this group holds no heatmaps" if figure else "This group is empty"
    issue = HeatmapIssue(
        code=IssueCode.EMPTY_HEATMAP_GROUP,
        severity=Severity.ERROR,
        heatmap_indices=(),
        property_name="group",
        message=f"{where}, so it was not checked.",
        recommendation="Add the heatmaps that belong to this group, or remove the group.",
        group=name,
    )
    return HeatmapReport(
        status=Status.NOT_COMPARABLE,
        heatmaps_checked=0,
        checks_performed=checks,
        issues=(issue,),
        summary=f"Group {name!r} is empty.",
        group=name,
    )


def _group_status(reports: list[HeatmapReport]) -> Status:
    """A one-heatmap group adds nothing; an empty or broken group makes the result incomplete."""
    statuses = {r.status for r in reports}
    if Status.DIFFERENCES_FOUND in statuses:
        return Status.DIFFERENCES_FOUND
    if Status.INCOMPLETE in statuses or any(r.has_errors for r in reports):
        return Status.INCOMPLETE
    if statuses == {Status.NOT_COMPARABLE}:
        return Status.NOT_COMPARABLE
    return Status.CONSISTENT


def _group_summary(status: Status, reports: dict[str, HeatmapReport]) -> str:
    counts: dict[Status, list[str]] = {}
    for name, report in reports.items():
        counts.setdefault(report.status, []).append(name)
    parts = [f"{s.value}: {', '.join(names)}" for s, names in counts.items()]
    return f"{len(reports)} groups checked, overall {status.value} ({'; '.join(parts)})."
