"""wisen-heatmapguard: catch inconsistent heatmap color scales before they mislead.

Read-only diagnostics for Matplotlib and Seaborn heatmaps. Nothing in this
package changes, redraws, saves or closes a figure.
"""

from .core import CHECKS, HeatmapConsistencyError, assert_heatmaps_consistent, check_heatmaps
from .groups import check_groups
from .inspect import HEATMAP_TYPES, HeatmapLookupError, find_heatmaps, inspect_heatmap
from .normalization import KNOWN_NORMALIZATIONS
from .reports import (
    HeatmapGroupReport,
    HeatmapInfo,
    HeatmapIssue,
    HeatmapReport,
    IssueCode,
    Severity,
    Status,
)

__version__ = "0.1.0"

__all__ = [
    "CHECKS",
    "HEATMAP_TYPES",
    "KNOWN_NORMALIZATIONS",
    "HeatmapConsistencyError",
    "HeatmapGroupReport",
    "HeatmapInfo",
    "HeatmapIssue",
    "HeatmapLookupError",
    "HeatmapReport",
    "IssueCode",
    "Severity",
    "Status",
    "__version__",
    "assert_heatmaps_consistent",
    "check_groups",
    "check_heatmaps",
    "find_heatmaps",
    "inspect_heatmap",
]
