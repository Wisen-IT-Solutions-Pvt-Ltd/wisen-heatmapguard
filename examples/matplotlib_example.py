"""Compare imshow() and pcolormesh() heatmaps that are meant to be read together."""

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LogNorm, Normalize

from wisen_heatmapguard import check_heatmaps, inspect_heatmap

rng = np.random.default_rng(0)
january = rng.uniform(0, 100, (6, 8))
february = rng.uniform(20, 80, (6, 8))
march = rng.uniform(1, 100, (6, 8))

fig, axes = plt.subplots(1, 3, figsize=(12, 3.5))
first = axes[0].imshow(january, cmap="viridis", vmin=0, vmax=100)
axes[0].set_title("January")
axes[1].imshow(february, cmap="viridis")  # autoscaled: 20 to 80, not 0 to 100
axes[1].set_title("February")
axes[2].pcolormesh(march, cmap="plasma", norm=LogNorm(vmin=1, vmax=100))
axes[2].set_title("March")
fig.colorbar(first, ax=axes[0], label="Visitors")

print(inspect_heatmap(axes[0]))
print()
print(check_heatmaps(axes))

# The fix is the caller's to make. One shared norm keeps the scales equal:
fig, axes = plt.subplots(1, 3, figsize=(12, 3.5))
shared = Normalize(vmin=0, vmax=100)
images = [ax.imshow(d, cmap="viridis", norm=shared) for ax, d in zip(axes, (january, february, march))]
fig.colorbar(images[0], ax=axes, label="Visitors")
print()
print(check_heatmaps(axes).summary)
