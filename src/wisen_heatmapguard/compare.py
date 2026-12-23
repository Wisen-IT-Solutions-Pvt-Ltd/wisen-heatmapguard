"""The four comparisons. Each returns at most one issue per underlying difference."""

from __future__ import annotations

from typing import Any

from .colormaps import DIFFERENT, SAME, UNKNOWN, Registry, is_reversed_pair
from .inspect import _Entry, is_finite_limit
from .normalization import (
    CENTER_PARAMETERS,
    RANGE_PARAMETERS,
    display_digits,
    format_norm,
    format_value,
    values_equal,
)
from .reports import HeatmapIssue, IssueCode, Severity

_REVIEW = "Review whether the difference is intentional."


def _issue(
    code: IssueCode,
    severity: Severity,
    entries: list[_Entry],
    property_name: str,
    message: str,
    recommendation: str,
    details: list[str],
    expected: Any = None,
    actual: Any = None,
) -> HeatmapIssue:
    return HeatmapIssue(
        code=code,
        severity=severity,
        heatmap_indices=tuple(e.info.index for e in entries),
        property_name=property_name,
        message=message,
        recommendation=recommendation,
        details=tuple(details),
        expected=expected,
        actual=actual,
    )


def _range(vmin: float | None, vmax: float | None, digits: int) -> str:
    return f"{format_value(vmin, digits)} to {format_value(vmax, digits)}"


def check_limits(entries: list[_Entry], rtol: float, atol: float) -> list[HeatmapIssue]:
    issues: list[HeatmapIssue] = []

    def has_limits(e: _Entry) -> bool:
        return is_finite_limit(e.info.vmin) and is_finite_limit(e.info.vmax)

    resolved = [e for e in entries if has_limits(e)]
    missing = [e for e in entries if not has_limits(e)]
    if missing:
        issues.append(
            _issue(
                IssueCode.MISSING_COLOR_LIMITS,
                Severity.ERROR,
                missing,
                "limits",
                "The color limits of these heatmaps are unset or not finite, so they were left "
                "out of the limit comparison. They were not autoscaled to find out.",
                "Pass vmin and vmax (or a norm with both limits) when creating the heatmap.",
                [f"{e.info.label}: vmin={e.info.vmin}, vmax={e.info.vmax}" for e in missing],
            )
        )
    if len(resolved) < 2:
        return issues
    ref = resolved[0].info

    def same(info: Any) -> bool:
        return values_equal((ref.vmin, ref.vmax), (info.vmin, info.vmax), rtol, atol)

    differing = [e for e in resolved[1:] if not same(e.info)]
    if differing:
        digits = display_digits([(e.info.vmin, e.info.vmax) for e in resolved])
        issues.append(
            _issue(
                IssueCode.COLOR_LIMIT_MISMATCH,
                Severity.WARNING,
                resolved,
                "limits",
                "These heatmaps use different color normalization ranges, so one color can "
                "stand for different values.",
                f"{_REVIEW} To share one scale, pass the same vmin and vmax, or the same norm "
                "object, to every heatmap.",
                [f"{e.info.label}: {_range(e.info.vmin, e.info.vmax, digits)}" for e in resolved],
                expected=[ref.vmin, ref.vmax],
                actual={e.info.index: [e.info.vmin, e.info.vmax] for e in differing},
            )
        )
    return issues


def check_normalization(
    entries: list[_Entry], rtol: float, atol: float, *, skip_range: bool
) -> list[HeatmapIssue]:
    ref = entries[0]
    if all(e.norm is ref.norm for e in entries):
        return []  # One shared norm object maps every heatmap identically.
    types = [e.info.norm_type for e in entries]
    if len(set(types)) > 1:
        return [
            _issue(
                IssueCode.NORMALIZATION_TYPE_MISMATCH,
                Severity.WARNING,
                entries,
                "normalization",
                "These heatmaps use different normalization methods, so equal values can map "
                "to different colors. Normalization parameters were not compared.",
                f"{_REVIEW} Heatmaps meant for side-by-side reading usually share one normalization method.",
                [f"{e.info.label}: {e.info.norm_type}" for e in entries],
                expected=ref.info.norm_type,
                actual={e.info.index: e.info.norm_type for e in entries if e.info.norm_type != types[0]},
            )
        ]
    if not ref.info.norm_supported:
        return [
            _issue(
                IssueCode.UNSUPPORTED_NORMALIZATION,
                Severity.INFO,
                entries,
                "normalization",
                f"The heatmaps use the same normalization class, {ref.info.norm_type}, but its "
                "configuration cannot be read through public attributes, so its parameters "
                "were not compared.",
                "To have the mapping confirmed, pass one shared norm object to every heatmap.",
                [f"{e.info.label}: {e.info.norm_type}" for e in entries],
            )
        ]
    issues = []
    keys = [k for k in ref.info.norm_parameters if not (skip_range and k in RANGE_PARAMETERS)]
    differing_keys = [
        k
        for k in keys
        if any(
            not values_equal(ref.info.norm_parameters.get(k), e.info.norm_parameters.get(k), rtol, atol)
            for e in entries[1:]
        )
    ]
    center = [k for k in differing_keys if k in CENTER_PARAMETERS]
    other = [k for k in differing_keys if k not in CENTER_PARAMETERS]
    if center:
        issues.append(
            _parameter_issue(
                IssueCode.NORMALIZATION_CENTER_MISMATCH,
                entries,
                center,
                "The heatmaps use different normalization center values, so the color at the "
                "middle of the colormap marks a different value in each.",
                rtol,
                atol,
            )
        )
    if other:
        issues.append(
            _parameter_issue(
                IssueCode.NORMALIZATION_PARAMETER_MISMATCH,
                entries,
                other,
                f"The heatmaps use {ref.info.norm_type} with different settings "
                f"({', '.join(other)}), so equal values can map to different colors.",
                rtol,
                atol,
            )
        )
    return issues


def _parameter_issue(
    code: IssueCode, entries: list[_Entry], keys: list[str], message: str, rtol: float, atol: float
) -> HeatmapIssue:
    ref = entries[0].info

    def pick(info: Any) -> dict[str, Any]:
        return {k: info.norm_parameters.get(k) for k in keys}

    differing = [
        e
        for e in entries[1:]
        if any(
            not values_equal(ref.norm_parameters.get(k), e.info.norm_parameters.get(k), rtol, atol)
            for k in keys
        )
    ]
    digits = display_digits([tuple(pick(e.info).values()) for e in entries])
    return _issue(
        code,
        Severity.WARNING,
        entries,
        "normalization." + ",".join(keys),
        message,
        f"{_REVIEW} Passing one shared norm object keeps these settings equal.",
        [f"{e.info.label}: {format_norm(e.info.norm_type, pick(e.info), digits)}" for e in entries],
        expected=pick(ref),
        actual={e.info.index: pick(e.info) for e in differing},
    )


def check_colormap(entries: list[_Entry], registry: Registry) -> list[HeatmapIssue]:
    ref = entries[0]
    relations = [registry.relation(ref.cmap, e.cmap) for e in entries[1:]]
    issues = []
    if DIFFERENT in relations:
        show_count = len({e.info.cmap_colors for e in entries}) > 1
        details = []
        same_name_differs = False
        for e, rel in zip(entries, [SAME, *relations]):
            text = f"{e.info.label}: {e.info.cmap}"
            if show_count:
                text += f" ({e.info.cmap_colors} colors)"
            if (
                rel == DIFFERENT
                and e.info.cmap == ref.info.cmap
                and e.info.cmap_colors == ref.info.cmap_colors
            ):
                text += " (same name, different colors)"
                same_name_differs = True
            details.append(text)
        notes = _colormap_notes(entries)
        if same_name_differs:
            notes.append(
                "Some share a name but hold different colors. Seaborn's center= argument, for "
                "one, builds a new colormap from each heatmap's own data range."
            )
        issues.append(
            _issue(
                IssueCode.COLORMAP_MISMATCH,
                Severity.WARNING,
                entries,
                "colormap",
                " ".join(["These heatmaps use different colormaps.", *notes]),
                f"{_REVIEW} Heatmaps meant to be read against each other usually share one colormap.",
                details,
                expected=ref.info.cmap,
                actual={
                    e.info.index: e.info.cmap for e, rel in zip(entries[1:], relations) if rel == DIFFERENT
                },
            )
        )
    unknown = [e for e, rel in zip(entries[1:], relations) if rel == UNKNOWN]
    if unknown:
        group = [ref, *unknown]
        issues.append(
            _issue(
                IssueCode.UNVERIFIABLE_COLORMAP,
                Severity.INFO,
                group,
                "colormap",
                f"These heatmaps use custom colormaps named {ref.info.cmap!r}. Their names "
                "match, but their colors cannot be compared reliably, so they may still differ.",
                "To have the colormap confirmed, pass the same colormap object to every heatmap.",
                [f"{e.info.label}: {e.info.cmap} ({e.info.cmap_colors} colors)" for e in group],
            )
        )
    return issues


def _colormap_notes(entries: list[_Entry]) -> list[str]:
    notes = []
    infos = [e.info for e in entries]
    for i, a in enumerate(infos):
        for b in infos[i + 1 :]:
            if is_reversed_pair(a.cmap, b.cmap):
                notes.append(f"{b.label} uses {b.cmap!r}, the reversed form of {a.cmap!r} in {a.label}.")
    categories = {i.cmap_category for i in infos}
    if None not in categories and len(categories) > 1:
        kinds = ", ".join(f"{i.label} is {i.cmap_category}" for i in infos)
        notes.append(f"They mix colormap kinds: {kinds}.")
    return notes


def check_colorbar(entries: list[_Entry]) -> list[HeatmapIssue]:
    issues = []
    unknown = [e for e in entries if e.info.has_colorbar is None]
    known = [e for e in entries if e.info.has_colorbar is not None]
    if unknown:
        issues.append(
            _issue(
                IssueCode.UNRESOLVED_COLORBAR,
                Severity.INFO,
                unknown,
                "colorbar",
                "The figure has a colorbar that may stand for these heatmaps, but public "
                "Matplotlib attributes do not link it to them (for example, a colorbar made for "
                "another heatmap with equal settings, or for a standalone ScalarMappable). Their "
                "colorbar was not compared.",
                "If one colorbar stands for several heatmaps, give them the same norm object and "
                "colormap so the link can be confirmed.",
                [f"{e.info.label}: colorbar unknown" for e in unknown],
            )
        )
    if len({e.info.has_colorbar for e in known}) > 1:
        issues.append(
            _issue(
                IssueCode.COLORBAR_PRESENCE_MISMATCH,
                Severity.WARNING,
                known,
                "colorbar",
                "Some of these heatmaps have a colorbar and some do not. That can be "
                "intentional, but a heatmap without one gives no way to read its values.",
                f"{_REVIEW}",
                [f"{e.info.label}: {'colorbar' if e.info.has_colorbar else 'no colorbar'}" for e in known],
                expected=known[0].info.has_colorbar,
                actual={
                    e.info.index: e.info.has_colorbar
                    for e in known
                    if e.info.has_colorbar != known[0].info.has_colorbar
                },
            )
        )
    labelled = [e for e in known if e.info.has_colorbar]
    labels = [e.info.colorbar_label for e in labelled]
    if len(set(labels)) > 1:
        issues.append(
            _issue(
                IssueCode.COLORBAR_LABEL_MISMATCH,
                Severity.WARNING,
                labelled,
                "colorbar.label",
                "The colorbars of these heatmaps have different labels, which can mean "
                "different quantities or units.",
                f"{_REVIEW} Heatmaps that show the same quantity usually share one label.",
                [f"{e.info.label}: {e.info.colorbar_label or '(no label)'}" for e in labelled],
                expected=labels[0],
                actual={
                    e.info.index: e.info.colorbar_label
                    for e in labelled
                    if e.info.colorbar_label != labels[0]
                },
            )
        )
    return issues
