"""Describe Matplotlib normalization objects through their public attributes."""

from __future__ import annotations

import math
import numbers
from typing import Any

from matplotlib import colors as mcolors

# Public attributes read for each built-in normalization class. ``vmin`` and
# ``vmax`` are left out here because the limit check compares them.
_PARAMETERS: dict[str, tuple[str, ...]] = {
    "Normalize": ("clip",),
    "NoNorm": (),
    "LogNorm": ("clip",),
    "SymLogNorm": ("linthresh", "clip"),
    "AsinhNorm": ("linear_width", "clip"),
    "PowerNorm": ("gamma", "clip"),
    "TwoSlopeNorm": ("vcenter",),
    "CenteredNorm": ("vcenter", "halfrange", "clip"),
    "BoundaryNorm": ("boundaries", "Ncmap", "extend", "clip"),
}

# Classes recognized by name whose configuration cannot be read publicly.
_OPAQUE = ("FuncNorm",)

#: Built-in normalization classes this package recognizes.
KNOWN_NORMALIZATIONS: dict[str, type] = {
    name: getattr(mcolors, name)
    for name in (*_PARAMETERS, *_OPAQUE)
    if isinstance(getattr(mcolors, name, None), type)
}

#: Parameters that set a center point. Differences get their own issue code.
CENTER_PARAMETERS = frozenset({"vcenter"})

#: Parameters that follow from the color limits, so a limit check already covers them.
RANGE_PARAMETERS = frozenset({"halfrange"})

_RENAMES = {"Ncmap": "ncolors"}


def plain(value: Any) -> Any:
    """Convert NumPy scalars and arrays to plain Python values."""
    if value is None or isinstance(value, (bool, str)):
        return value
    if hasattr(value, "item") and getattr(value, "ndim", 1) == 0:
        value = value.item()
        if isinstance(value, bool):
            return value
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, numbers.Real):
        return float(value)
    if hasattr(value, "tolist"):
        return plain(value.tolist())
    if isinstance(value, (list, tuple)):
        return tuple(plain(v) for v in value)
    return value


def describe_norm(norm: Any) -> tuple[str, dict[str, Any], bool]:
    """Return ``(type name, parameters, supported)`` for a normalization object.

    ``supported`` is ``False`` when the parameters cannot be read, as for custom
    subclasses and :class:`~matplotlib.colors.FuncNorm`.
    """
    if norm is None:
        return "None", {}, False
    cls = type(norm)
    name = cls.__name__
    if KNOWN_NORMALIZATIONS.get(name) is not cls:
        return f"{cls.__module__}.{cls.__qualname__}", {}, False
    if name in _OPAQUE:
        return name, {}, False
    params = {
        _RENAMES.get(attr, attr): plain(getattr(norm, attr))
        for attr in _PARAMETERS[name]
        if hasattr(norm, attr)
    }
    return name, params, True


def values_equal(a: Any, b: Any, rtol: float, atol: float) -> bool:
    """Compare configuration values, numbers within tolerance."""
    if isinstance(a, tuple) and isinstance(b, tuple):
        return len(a) == len(b) and all(values_equal(x, y, rtol, atol) for x, y in zip(a, b))
    if _is_number(a) and _is_number(b):
        if math.isnan(a) or math.isnan(b):
            return math.isnan(a) and math.isnan(b)
        return math.isclose(a, b, rel_tol=rtol, abs_tol=atol)
    return type(a) is type(b) and a == b


def _is_number(value: Any) -> bool:
    return isinstance(value, numbers.Real) and not isinstance(value, bool)


def format_norm(name: str, params: dict[str, Any], digits: int = 6) -> str:
    """``TwoSlopeNorm(vcenter=0)``-style text."""
    if not params:
        return name
    inner = ", ".join(f"{k}={format_value(v, digits)}" for k, v in params.items())
    return f"{name}({inner})"


def format_value(value: Any, digits: int = 6) -> str:
    if _is_number(value):
        return f"{value:.{digits}g}"
    if isinstance(value, tuple):
        return "[" + ", ".join(format_value(v, digits) for v in value) + "]"
    return repr(value) if isinstance(value, str) else str(value)


def display_digits(values: list[Any]) -> int:
    """Fewest significant digits (6, 10 or 17) that keep distinct values distinct."""
    for digits in (6, 10):
        if len({format_value(v, digits) for v in values}) == len({repr(v) for v in values}):
            return digits
    return 17
