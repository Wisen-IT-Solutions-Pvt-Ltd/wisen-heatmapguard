# Changelog

## 0.1.1 (2026-12-23)

Documentation and package metadata only; no code changes.

- README and PyPI project links now point to the Matplotlib and Seaborn courses.

## 0.1.0 (2026-12-22)

First version.

- `check_heatmaps()` compares color limits, normalization (type, parameters, center), colormaps
  and colorbars across heatmaps given as axes, artists, a `plt.subplots()` array or a figure.
- `check_groups()` compares heatmaps within named groups only.
- `inspect_heatmap()` and `find_heatmaps()` read one heatmap's color-mapping metadata.
- `assert_heatmaps_consistent()` raises `HeatmapConsistencyError` for tests and CI.
- Reports with stable issue codes, severities, statuses, text output and JSON export.
- Supports `imshow`, `pcolormesh`, `pcolor` and `seaborn.heatmap`, all read-only.
- Detects reversed colormaps, sequential-versus-diverging mixes, discrete color counts, and
  same-named listed colormaps with different colors (such as those Seaborn's `center=` creates).

Not included: automatic fixes, colormap comparison beyond listed colors, colorbar tick checks.
