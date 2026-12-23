"""Report models: plain dataclasses that hold no Matplotlib objects."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class Severity(str, Enum):
    """How much attention an issue needs."""

    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"

    def __str__(self) -> str:
        return self.value


class Status(str, Enum):
    """Overall result of a comparison."""

    CONSISTENT = "CONSISTENT"
    DIFFERENCES_FOUND = "DIFFERENCES_FOUND"
    INCOMPLETE = "INCOMPLETE"
    NOT_COMPARABLE = "NOT_COMPARABLE"

    def __str__(self) -> str:
        return self.value


class IssueCode(str, Enum):
    """Stable, machine-readable issue codes."""

    COLOR_LIMIT_MISMATCH = "COLOR_LIMIT_MISMATCH"
    COLORMAP_MISMATCH = "COLORMAP_MISMATCH"
    NORMALIZATION_TYPE_MISMATCH = "NORMALIZATION_TYPE_MISMATCH"
    NORMALIZATION_PARAMETER_MISMATCH = "NORMALIZATION_PARAMETER_MISMATCH"
    NORMALIZATION_CENTER_MISMATCH = "NORMALIZATION_CENTER_MISMATCH"
    COLORBAR_PRESENCE_MISMATCH = "COLORBAR_PRESENCE_MISMATCH"
    COLORBAR_LABEL_MISMATCH = "COLORBAR_LABEL_MISMATCH"
    MISSING_COLOR_LIMITS = "MISSING_COLOR_LIMITS"
    AMBIGUOUS_HEATMAP_ARTIST = "AMBIGUOUS_HEATMAP_ARTIST"
    UNSUPPORTED_HEATMAP_TYPE = "UNSUPPORTED_HEATMAP_TYPE"
    UNSUPPORTED_NORMALIZATION = "UNSUPPORTED_NORMALIZATION"
    UNVERIFIABLE_COLORMAP = "UNVERIFIABLE_COLORMAP"
    UNRESOLVED_COLORBAR = "UNRESOLVED_COLORBAR"
    INSUFFICIENT_HEATMAPS = "INSUFFICIENT_HEATMAPS"
    EMPTY_HEATMAP_GROUP = "EMPTY_HEATMAP_GROUP"

    def __str__(self) -> str:
        return self.value


#: Codes for a confirmed, observable difference between heatmaps.
DIFFERENCE_CODES = frozenset(
    {
        IssueCode.COLOR_LIMIT_MISMATCH,
        IssueCode.COLORMAP_MISMATCH,
        IssueCode.NORMALIZATION_TYPE_MISMATCH,
        IssueCode.NORMALIZATION_PARAMETER_MISMATCH,
        IssueCode.NORMALIZATION_CENTER_MISMATCH,
        IssueCode.COLORBAR_PRESENCE_MISMATCH,
        IssueCode.COLORBAR_LABEL_MISMATCH,
    }
)

#: Codes meaning that part of a requested check could not be done.
INCOMPLETE_CODES = frozenset(
    {
        IssueCode.MISSING_COLOR_LIMITS,
        IssueCode.AMBIGUOUS_HEATMAP_ARTIST,
        IssueCode.UNSUPPORTED_HEATMAP_TYPE,
        IssueCode.UNSUPPORTED_NORMALIZATION,
        IssueCode.UNVERIFIABLE_COLORMAP,
        IssueCode.UNRESOLVED_COLORBAR,
        IssueCode.EMPTY_HEATMAP_GROUP,
    }
)


def _jsonable(value: Any) -> Any:
    """Turn report values into JSON-safe values. NaN and infinity become strings."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, bool) or value is None or isinstance(value, (int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return str(value)


@dataclass(frozen=True)
class HeatmapInfo:
    """Color-mapping metadata of one heatmap. ``None`` means unknown."""

    index: int | None
    title: str | None
    artist_type: str
    vmin: float | None
    vmax: float | None
    cmap: str | None
    cmap_colors: int | None
    cmap_category: str | None
    norm_type: str
    norm_parameters: dict[str, Any]
    norm_supported: bool
    has_colorbar: bool | None
    colorbar_label: str | None

    @property
    def label(self) -> str:
        """Human-readable name used in messages, numbered from 1."""
        number = "?" if self.index is None else self.index + 1
        return f"Heatmap {number}" + (f" ({self.title})" if self.title else "")

    def to_dict(self) -> dict[str, Any]:
        return _jsonable(
            {
                "index": self.index,
                "title": self.title,
                "artist_type": self.artist_type,
                "vmin": self.vmin,
                "vmax": self.vmax,
                "cmap": self.cmap,
                "cmap_colors": self.cmap_colors,
                "cmap_category": self.cmap_category,
                "norm_type": self.norm_type,
                "norm_parameters": self.norm_parameters,
                "norm_supported": self.norm_supported,
                "has_colorbar": self.has_colorbar,
                "colorbar_label": self.colorbar_label,
            }
        )


@dataclass(frozen=True)
class HeatmapIssue:
    """One finding. ``heatmap_indices`` are zero-based input positions."""

    code: IssueCode
    severity: Severity
    heatmap_indices: tuple[int, ...]
    property_name: str
    message: str
    recommendation: str
    details: tuple[str, ...] = ()
    expected: Any = None
    actual: Any = None
    group: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return _jsonable(
            {
                "code": self.code,
                "severity": self.severity,
                "heatmap_indices": self.heatmap_indices,
                "property_name": self.property_name,
                "message": self.message,
                "recommendation": self.recommendation,
                "details": self.details,
                "expected": self.expected,
                "actual": self.actual,
                "group": self.group,
            }
        )

    def format(self) -> str:
        lines = [f"[{self.code}] {self.severity}"]
        lines += list(self.details)
        lines.append(self.message)
        lines.append(f"Recommendation: {self.recommendation}")
        return "\n".join(lines)


class _ReportMixin:
    issues: tuple[HeatmapIssue, ...]

    @property
    def has_errors(self) -> bool:
        return any(i.severity is Severity.ERROR for i in self.issues)

    @property
    def has_warnings(self) -> bool:
        return any(i.severity is Severity.WARNING for i in self.issues)

    @property
    def is_complete(self) -> bool:
        """``True`` when every requested property of every heatmap was checked."""
        return not any(i.code in INCOMPLETE_CODES for i in self.issues)

    @property
    def codes(self) -> tuple[IssueCode, ...]:
        """Issue codes in report order, without repeats."""
        return tuple(dict.fromkeys(i.code for i in self.issues))

    def to_dict(self) -> dict[str, Any]:  # pragma: no cover - overridden
        raise NotImplementedError

    def to_json(self, path: str | Path | None = None, *, indent: int | None = 2) -> str:
        """Return the report as JSON text, and also write it to ``path`` if given."""
        text = json.dumps(self.to_dict(), indent=indent, allow_nan=False)
        if path is not None:
            Path(path).write_text(text + "\n", encoding="utf-8")
        return text

    def __str__(self) -> str:
        return self.format()  # type: ignore[attr-defined]


@dataclass(frozen=True)
class HeatmapReport(_ReportMixin):
    """Result of :func:`check_heatmaps`."""

    status: Status
    heatmaps_checked: int
    checks_performed: tuple[str, ...]
    issues: tuple[HeatmapIssue, ...]
    summary: str
    heatmaps: tuple[HeatmapInfo, ...] = ()
    group: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "heatmaps_checked": self.heatmaps_checked,
            "checks_performed": list(self.checks_performed),
            "issues": [i.to_dict() for i in self.issues],
            "summary": self.summary,
            "heatmaps": [h.to_dict() for h in self.heatmaps],
            "group": self.group,
        }

    def format(self) -> str:
        lines = ["wisen-heatmapguard Report", ""]
        if self.group is not None:
            lines.append(f"Group: {self.group}")
        lines += [
            f"Heatmaps checked: {self.heatmaps_checked}",
            f"Status: {self.status}",
            f"Checks: {', '.join(self.checks_performed)}",
            "",
        ]
        lines += _format_findings(self.issues)
        lines += ["", "No plots were modified."]
        return "\n".join(lines)


@dataclass(frozen=True)
class HeatmapGroupReport(_ReportMixin):
    """Result of :func:`check_groups`: one :class:`HeatmapReport` per group."""

    status: Status
    groups: dict[str, HeatmapReport]
    checks_performed: tuple[str, ...]
    summary: str
    issues: tuple[HeatmapIssue, ...] = field(init=False)

    def __post_init__(self) -> None:
        issues = tuple(i for report in self.groups.values() for i in report.issues)
        object.__setattr__(self, "issues", issues)

    @property
    def heatmaps_checked(self) -> int:
        return sum(r.heatmaps_checked for r in self.groups.values())

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "heatmaps_checked": self.heatmaps_checked,
            "checks_performed": list(self.checks_performed),
            "summary": self.summary,
            "groups": {name: r.to_dict() for name, r in self.groups.items()},
        }

    def format(self) -> str:
        lines = [
            "wisen-heatmapguard Group Report",
            "",
            f"Groups: {len(self.groups)}",
            f"Heatmaps checked: {self.heatmaps_checked}",
            f"Status: {self.status}",
            f"Checks: {', '.join(self.checks_performed)}",
        ]
        for name, report in self.groups.items():
            lines += ["", f"== {name}: {report.status} ({report.heatmaps_checked} heatmaps) =="]
            lines += _format_findings(report.issues)
        lines += ["", "No plots were modified."]
        return "\n".join(lines)


def _format_findings(issues: tuple[HeatmapIssue, ...]) -> list[str]:
    if not issues:
        return ["No findings."]
    lines = ["Findings:"]
    for issue in issues:
        lines += ["", issue.format()]
    return lines
