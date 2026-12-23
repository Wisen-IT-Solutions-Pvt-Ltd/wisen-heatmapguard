"""Find heatmap artists and read their color-mapping metadata, read-only."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from matplotlib.axes import Axes
from matplotlib.collections import QuadMesh
from matplotlib.figure import FigureBase
from matplotlib.image import AxesImage

from .colormaps import DIFFERENT, SAME, Registry
from .normalization import describe_norm, plain
from .reports import HeatmapInfo, IssueCode

try:  # Matplotlib 3.8+: the artist returned by pcolor().
    from matplotlib.collections import PolyQuadMesh
except ImportError:  # pragma: no cover - older Matplotlib
    PolyQuadMesh = None

#: Artist classes treated as heatmaps.
HEATMAP_TYPES: tuple[type, ...] = tuple(t for t in (AxesImage, QuadMesh, PolyQuadMesh) if t is not None)

#: Axes projections whose heatmaps are inspected.
SUPPORTED_PROJECTIONS = frozenset({"rectilinear", "polar"})

_COLORBAR_AXES_LABEL = "<colorbar>"


class HeatmapLookupError(ValueError):
    """No single heatmap could be selected. ``code`` is the matching issue code."""

    def __init__(self, message: str, code: IssueCode) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class _Entry:
    """A heatmap under comparison. Lives only for the duration of one check."""

    info: HeatmapInfo
    norm: Any
    cmap: Any


class _Context:
    """Per-call caches, so a figure is scanned at most once per check."""

    def __init__(self) -> None:
        self.registry = Registry()
        self._figures: dict[int, _FigureColorbars] = {}

    def colorbars(self, figure: Any) -> _FigureColorbars:
        key = id(figure)
        if key not in self._figures:
            self._figures[key] = _FigureColorbars(figure)
        return self._figures[key]


class _FigureColorbars:
    """The colorbars found in a figure through public attributes."""

    def __init__(self, figure: Any) -> None:
        self.colorbars: list[Any] = []
        owned: set[int] = set()
        labelled: list[Any] = []
        for ax in _all_axes(figure):
            if ax.get_label() == _COLORBAR_AXES_LABEL:
                labelled.append(ax)
                continue
            for artist in _colormapped_artists(ax):
                cb = getattr(artist, "colorbar", None)
                if cb is not None and id(cb.ax) not in owned:
                    owned.add(id(cb.ax))
                    self.colorbars.append(cb)
        self.axes_ids = owned | {id(ax) for ax in labelled}
        # Colorbar axes whose mappable is not on any axes, e.g. a ScalarMappable.
        self.unlinked = [ax for ax in labelled if id(ax) not in owned]

    def is_colorbar_axes(self, ax: Any) -> bool:
        return id(ax) in self.axes_ids


def _root_figure(artist: Any) -> Any:
    fig = getattr(artist, "figure", None)
    while fig is not None and getattr(fig, "figure", fig) is not fig:
        fig = fig.figure
    return fig


def _all_axes(figure: Any) -> list[Any]:
    seen: dict[int, Any] = {}
    stack = [figure]
    while stack:
        fig = stack.pop(0)
        for ax in fig.axes:
            seen.setdefault(id(ax), ax)
        stack.extend(getattr(fig, "subfigs", ()))
    return list(seen.values())


def _is_colormapped(artist: Any) -> bool:
    """False for RGB(A) images and meshes, which do not use a colormap."""
    array = artist.get_array()
    return array is not None and getattr(array, "ndim", 2) <= 2


def _colormapped_artists(ax: Any) -> list[Any]:
    found = [a for a in ax.images if isinstance(a, HEATMAP_TYPES)]
    found += [c for c in ax.collections if isinstance(c, HEATMAP_TYPES)]
    return [a for a in found if _is_colormapped(a)]


def find_heatmaps(target: Any) -> list[Any]:
    """Return the supported heatmap artists on an axes or figure.

    For a figure, colorbar axes are skipped. The artists are returned so you can
    pick one with ``inspect_heatmap(ax, mappable=...)``; nothing is changed.
    """
    if isinstance(target, FigureBase):
        colorbars = _FigureColorbars(_root_figure(target) or target)
        return [
            artist
            for ax in _all_axes(target)
            if not colorbars.is_colorbar_axes(ax)
            for artist in _colormapped_artists(ax)
        ]
    if isinstance(target, Axes):
        fig = _root_figure(target)
        if fig is not None and _FigureColorbars(fig).is_colorbar_axes(target):
            return []
        return _colormapped_artists(target)
    raise TypeError(f"find_heatmaps() expects a Matplotlib Axes or Figure, got {type(target).__name__}")


def inspect_heatmap(target: Any, *, mappable: Any = None) -> HeatmapInfo:
    """Read the color-mapping metadata of one heatmap.

    ``target`` is an :class:`~matplotlib.axes.Axes` holding exactly one heatmap,
    or a heatmap artist such as the ``AxesImage`` returned by ``imshow()``. When
    an axes holds several heatmaps, pass the one you mean as ``mappable``.

    Raises :class:`HeatmapLookupError` when no single heatmap can be selected,
    and :class:`TypeError` for objects that are not axes or heatmap artists.
    """
    return _inspect(target, mappable, None, _Context()).info


def _inspect(target: Any, mappable: Any, index: int | None, ctx: _Context) -> _Entry:
    artist = _select(target, mappable, ctx)
    ax = artist.axes
    vmin, vmax = (_limit(v) for v in artist.get_clim())
    cmap = artist.get_cmap()
    norm = artist.norm
    norm_type, norm_parameters, norm_supported = describe_norm(norm)
    has_colorbar, colorbar_label = _colorbar_state(artist, ctx)
    name = getattr(cmap, "name", None)
    info = HeatmapInfo(
        index=index,
        title=_title(ax),
        artist_type=type(artist).__name__,
        vmin=vmin,
        vmax=vmax,
        cmap=name if isinstance(name, str) and name else None,
        cmap_colors=getattr(cmap, "N", None),
        cmap_category=ctx.registry.category(cmap),
        norm_type=norm_type,
        norm_parameters=norm_parameters,
        norm_supported=norm_supported,
        has_colorbar=has_colorbar,
        colorbar_label=colorbar_label,
    )
    return _Entry(info=info, norm=norm, cmap=cmap)


def _select(target: Any, mappable: Any, ctx: _Context) -> Any:
    if isinstance(target, HEATMAP_TYPES):
        if mappable is not None:
            raise TypeError("pass mappable= only together with an Axes")
        if not _is_colormapped(target):
            raise HeatmapLookupError(
                f"This {type(target).__name__} shows RGB(A) colors directly, so it has no "
                "color scale to compare.",
                IssueCode.UNSUPPORTED_HEATMAP_TYPE,
            )
        return target
    if not isinstance(target, Axes):
        raise TypeError(
            "expected a Matplotlib Axes or a heatmap artist (AxesImage, QuadMesh), "
            f"got {type(target).__name__}"
        )
    fig = _root_figure(target)
    if fig is not None and ctx.colorbars(fig).is_colorbar_axes(target):
        raise HeatmapLookupError(
            "This axes holds a colorbar, not a heatmap.", IssueCode.UNSUPPORTED_HEATMAP_TYPE
        )
    if target.name not in SUPPORTED_PROJECTIONS:
        raise HeatmapLookupError(
            f"Axes with the {target.name!r} projection are not supported.",
            IssueCode.UNSUPPORTED_HEATMAP_TYPE,
        )
    candidates = _colormapped_artists(target)
    if mappable is not None:
        if not isinstance(mappable, HEATMAP_TYPES):
            raise TypeError(f"mappable must be a heatmap artist, got {type(mappable).__name__}")
        if not any(mappable is c for c in candidates):
            raise ValueError("mappable is not a color-mapped heatmap on this axes")
        return mappable
    if len(candidates) == 1:
        return candidates[0]
    if candidates:
        kinds = ", ".join(type(c).__name__ for c in candidates)
        raise HeatmapLookupError(
            f"This axes holds {len(candidates)} heatmap artists ({kinds}). Pass the one to "
            "compare as an artist or as inspect_heatmap(ax, mappable=...).",
            IssueCode.AMBIGUOUS_HEATMAP_ARTIST,
        )
    others = sorted({type(a).__name__ for a in (*target.images, *target.collections)})
    found = f" It holds: {', '.join(others)}." if others else ""
    raise HeatmapLookupError(
        "No supported heatmap (imshow, pcolormesh, pcolor or seaborn.heatmap) was found "
        f"on this axes.{found}",
        IssueCode.UNSUPPORTED_HEATMAP_TYPE,
    )


def _limit(value: Any) -> float | None:
    value = plain(value)
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _title(ax: Any) -> str | None:
    if ax is None:
        return None
    for loc in ("center", "left", "right"):
        text = ax.get_title(loc=loc)
        if text:
            return text
    return None


def _colorbar_label(cb: Any) -> str:
    axis_label = cb.ax.get_ylabel if cb.orientation == "vertical" else cb.ax.get_xlabel
    return axis_label()


def _colorbar_state(artist: Any, ctx: _Context) -> tuple[bool | None, str | None]:
    """``True`` with its label, ``False``, or ``None`` when it cannot be told."""
    own = getattr(artist, "colorbar", None)
    if own is not None:
        return True, _colorbar_label(own)
    fig = _root_figure(artist)
    if fig is None:
        return None, None
    found = ctx.colorbars(fig)
    possible = False
    for cb in found.colorbars:
        other = cb.mappable
        relation = ctx.registry.relation(other.cmap, artist.cmap)
        # A colorbar of another heatmap that shares this norm object and colormap
        # shows exactly this heatmap's mapping, so it is linked by construction.
        if other.norm is artist.norm and relation == SAME:
            return True, _colorbar_label(cb)
        # A colorbar with a different mapping cannot be this heatmap's. One with an
        # equal-looking mapping might be meant for it, but that would be a guess.
        if relation != DIFFERENT and _same_mapping_values(other, artist):
            possible = True
    if possible or found.unlinked:
        return None, None
    return False, None


def _same_mapping_values(a: Any, b: Any) -> bool:
    type_a, params_a, _ = describe_norm(a.norm)
    type_b, params_b, _ = describe_norm(b.norm)
    limits_a = tuple(_limit(v) for v in a.get_clim())
    limits_b = tuple(_limit(v) for v in b.get_clim())
    return type_a == type_b and params_a == params_b and limits_a == limits_b


def is_finite_limit(value: float | None) -> bool:
    return value is not None and math.isfinite(value)
