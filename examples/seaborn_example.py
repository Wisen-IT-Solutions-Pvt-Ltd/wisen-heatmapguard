"""Check Seaborn heatmaps. Requires: pip install "wisen-heatmapguard[seaborn]"."""

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

from wisen_heatmapguard import check_heatmaps

rng = np.random.default_rng(1)
before = rng.normal(0, 1.0, (5, 5))
after = rng.normal(0, 0.3, (5, 5))

# Each sns.heatmap() call picks its own color range unless vmin and vmax are given.
fig, axes = plt.subplots(1, 2, figsize=(9, 4))
sns.heatmap(before, ax=axes[0], cmap="vlag", center=0, cbar_kws={"label": "z-score"})
sns.heatmap(after, ax=axes[1], cmap="vlag", center=0, cbar_kws={"label": "z-score"})
axes[0].set_title("Before")
axes[1].set_title("After")
print(check_heatmaps(axes))

# Same range on both: the comparison is now consistent.
fig, axes = plt.subplots(1, 2, figsize=(9, 4))
for ax, data in zip(axes, (before, after)):
    sns.heatmap(data, ax=ax, cmap="vlag", center=0, vmin=-3, vmax=3, cbar_kws={"label": "z-score"})
print()
print(check_heatmaps(axes).summary)
