"""Check a dashboard figure group by group, save JSON, and fail a CI run on differences."""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from wisen_heatmapguard import HeatmapConsistencyError, assert_heatmaps_consistent, check_groups

rng = np.random.default_rng(2)
fig, axes = plt.subplots(2, 3, figsize=(12, 7))
regions = ("North", "South", "West")

# Row 1: sales in units, one shared scale. Row 2: revenue, with one panel left on autoscale.
for ax, region in zip(axes[0], regions):
    ax.imshow(rng.uniform(0, 500, (4, 7)), cmap="Blues", vmin=0, vmax=500)
    ax.set_title(f"Sales {region}")
for ax, region in zip(axes[1], regions):
    vmax = None if region == "West" else 10_000
    ax.imshow(rng.uniform(0, 8_000, (4, 7)), cmap="Greens", vmin=0, vmax=vmax)
    ax.set_title(f"Revenue {region}")

# Sales and revenue are different quantities, so they are only compared within each group.
report = check_groups({"sales": axes[0], "revenue": axes[1]}, compare=["limits", "colormap"])
print(report)

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("heatmap_report.json")
report.to_json(out)
print(f"\nJSON report written to {out}")

# In a test suite or CI job, raise instead:
try:
    assert_heatmaps_consistent(axes[1], compare=["limits", "colormap"])
except HeatmapConsistencyError as error:
    print(f"\nCI check failed: {error.report.summary}")
