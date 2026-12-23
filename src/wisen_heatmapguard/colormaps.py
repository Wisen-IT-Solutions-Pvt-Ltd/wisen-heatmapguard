"""Name-based colormap facts and a conservative colormap comparison."""

from __future__ import annotations

from typing import Any

import matplotlib
import numpy as np
from matplotlib import colors as mcolors

# Categories from Matplotlib's "Choosing Colormaps" guide, plus Seaborn's own
# registered colormaps. Used only to explain a difference, never to judge one.
# fmt: off
_CATEGORIES: dict[str, tuple[str, ...]] = {
    "sequential": (
        "viridis", "plasma", "inferno", "magma", "cividis",
        "Greys", "Purples", "Blues", "Greens", "Oranges", "Reds",
        "YlOrBr", "YlOrRd", "OrRd", "PuRd", "RdPu", "BuPu", "GnBu", "PuBu",
        "YlGnBu", "PuBuGn", "BuGn", "YlGn",
        "binary", "gist_yarg", "gist_gray", "gray", "grey", "bone", "pink",
        "spring", "summer", "autumn", "winter", "cool", "Wistia",
        "hot", "afmhot", "gist_heat", "copper",
        "rocket", "mako", "flare", "crest",
    ),
    "diverging": (
        "PiYG", "PRGn", "BrBG", "PuOr", "RdGy", "RdBu", "RdYlBu", "RdYlGn",
        "Spectral", "coolwarm", "bwr", "seismic", "berlin", "managua", "vanimo",
        "vlag", "icefire",
    ),
    "cyclic": ("twilight", "twilight_shifted", "hsv"),
    "qualitative": (
        "Pastel1", "Pastel2", "Paired", "Accent", "Dark2",
        "Set1", "Set2", "Set3", "tab10", "tab20", "tab20b", "tab20c",
    ),
}
# fmt: on
_CATEGORY_OF = {name: cat for cat, names in _CATEGORIES.items() for name in names}

SAME, DIFFERENT, UNKNOWN = "same", "different", "unknown"


def base_name(name: str) -> str:
    """``"RdBu_r"`` -> ``"RdBu"``."""
    return name[:-2] if name.endswith("_r") else name


def is_reversed_pair(a: str | None, b: str | None) -> bool:
    return bool(a and b) and a != b and (a == b + "_r" or b == a + "_r")


class Registry:
    """Looks up registered colormaps once per check, without changing the registry."""

    def __init__(self) -> None:
        self._types: dict[str, type | None] = {}

    def is_registered(self, cmap: Any) -> bool:
        """``True`` when ``cmap`` has the name and class of a registered colormap."""
        name = getattr(cmap, "name", None)
        if not isinstance(name, str):
            return False
        if name not in self._types:
            # Indexing the registry returns a copy, so the registry is untouched.
            self._types[name] = type(matplotlib.colormaps[name]) if name in matplotlib.colormaps else None
        return self._types[name] is type(cmap)

    def category(self, cmap: Any) -> str | None:
        if not self.is_registered(cmap):
            return None
        return _CATEGORY_OF.get(base_name(cmap.name))

    def relation(self, a: Any, b: Any) -> str:
        """Whether two colormaps map to the same colors: same, different or unknown.

        Names and color counts are compared first. Two listed colormaps are then
        compared by their stored colors. Otherwise two registered colormaps with
        the same name are taken to be the same; anything else is unknown.
        """
        if a is b:
            return SAME
        if a is None or b is None:
            return UNKNOWN
        if getattr(a, "name", None) != getattr(b, "name", None) or a.N != b.N:
            return DIFFERENT
        if isinstance(a, mcolors.ListedColormap) and isinstance(b, mcolors.ListedColormap):
            same = np.array_equal(mcolors.to_rgba_array(a.colors), mcolors.to_rgba_array(b.colors))
            return SAME if same else DIFFERENT
        if self.is_registered(a) and self.is_registered(b):
            return SAME
        return UNKNOWN
