# wisen-heatmapguard

Catch inconsistent heatmap color scales before they mislead.

`wisen-heatmapguard` is a small, read-only diagnostic library for Matplotlib and Seaborn heatmaps.
Point it at heatmaps meant to be read side by side and it reports whether they use the same color
limits, normalization, colormap and colorbar setup. It reads plot metadata only: it never changes,
redraws, saves or closes a figure, and it never scans your data.

## Why color-scale consistency matters

In a heatmap, a color stands for a number. When two heatmaps sit next to each other, readers assume
that the same color means the same value. Matplotlib and Seaborn, though, pick each heatmap's color
range on their own unless you set it:

```text
Heatmap A: data 0–100   → colors span 0–100
Heatmap B: data 40–60   → colors span 40–60
```

With the same colormap, a value of 50 is a middle color in A and close to the top color in B. Other
settings can change the meaning of a color too: `LogNorm` against linear normalization, a different
center point, `RdBu` against `RdBu_r`, or a colorbar label in °C next to one in °F.

A difference is not always a mistake. Separate scales are right for different units, or to show
local detail. So this library reports *observable differences* for you to review. It never declares
a chart wrong and never fixes anything for you.

## Installation

```bash
pip install wisen-heatmapguard
```

Requires Python 3.10 or later and Matplotlib 3.7 or later (installed automatically, with its own
dependencies such as NumPy). Seaborn is optional. To install it alongside:

```bash
pip install "wisen-heatmapguard[seaborn]"
```

## Key features

- Compare color limits (`vmin`, `vmax`) with a configurable tolerance
- Compare normalization methods and their parameters, including center points
- Compare colormaps, and spot reversed (`_r`) colormaps and sequential-versus-diverging mixes
- Check colorbar presence and labels, without guessing colorbar associations
- Compare heatmaps within named groups, never across them
- Accept a figure, axes, a `plt.subplots()` array, or the heatmap artists themselves
- Get a structured report with stable issue codes, plain-text output and JSON export
- Use `assert_heatmaps_consistent()` to fail a test or CI job on a difference

## Quick start

```python
import matplotlib.pyplot as plt
from wisen_heatmapguard import check_heatmaps

data = [[10, 20], [30, 40]]
fig, axes = plt.subplots(1, 2)
axes[0].imshow(data, cmap="viridis", vmin=0, vmax=100)
axes[1].imshow(data, cmap="viridis", vmin=10, vmax=40)

report = check_heatmaps(axes)
print(report.status)  # DIFFERENCES_FOUND
print(report.issues[0].code)  # COLOR_LIMIT_MISMATCH
print(report.summary)  # 2 heatmaps checked (limits, normalization, colormap, colorbar): 1 difference found (COLOR_LIMIT_MISMATCH).
```

`print(report)` gives the full text report:

```python
import matplotlib.pyplot as plt
from wisen_heatmapguard import check_heatmaps

data = [[10, 20], [30, 40]]
fig, axes = plt.subplots(1, 2)
axes[0].imshow(data, cmap="viridis", vmin=0, vmax=100)
axes[1].imshow(data, cmap="viridis", vmin=10, vmax=40)
print(check_heatmaps(axes))
```

```text
wisen-heatmapguard Report

Heatmaps checked: 2
Status: DIFFERENCES_FOUND
Checks: limits, normalization, colormap, colorbar

Findings:

[COLOR_LIMIT_MISMATCH] WARNING
Heatmap 1: 0 to 100
Heatmap 2: 10 to 40
These heatmaps use different color normalization ranges, so one color can stand for different values.
Recommendation: Review whether the difference is intentional. To share one scale, pass the same vmin and vmax, or the same norm object, to every heatmap.

No plots were modified.
```

## Matplotlib heatmaps

`imshow()`, `pcolormesh()` and `pcolor()` heatmaps are supported. `inspect_heatmap()` shows what is
read from one of them:

```python
import matplotlib.pyplot as plt
from wisen_heatmapguard import inspect_heatmap

fig, ax = plt.subplots()
image = ax.imshow([[1, 2], [3, 4]], cmap="magma", vmin=0, vmax=5)
fig.colorbar(image, ax=ax, label="Temperature (°C)")

info = inspect_heatmap(ax)
print(info.vmin, info.vmax)  # 0.0 5.0
print(info.cmap)  # magma
print(info.norm_type)  # Normalize
print(info.has_colorbar)  # True
print(info.colorbar_label)  # Temperature (°C)
print(info.artist_type)  # AxesImage
```

`check_heatmaps()` accepts any of these:

- a sequence of axes, including the array that `plt.subplots()` returns (2-D arrays are flattened
  row by row)
- heatmap artists, such as the `AxesImage` returned by `imshow()`
- a single figure. Every heatmap on it is used, and colorbar axes and axes without a heatmap are
  skipped.

If an axes holds more than one heatmap artist, the library does not pick one for you. It reports
`AMBIGUOUS_HEATMAP_ARTIST`. To choose, pass the artist itself, or call
`inspect_heatmap(ax, mappable=artist)`. `find_heatmaps(ax_or_figure)` lists the candidates.

## Seaborn heatmaps

`sns.heatmap()` draws a Matplotlib `QuadMesh`, so Seaborn heatmaps are inspected like any other.
The library does not import Seaborn itself.

```python
import matplotlib.pyplot as plt
import seaborn as sns
from wisen_heatmapguard import check_heatmaps

fig, axes = plt.subplots(1, 2)
sns.heatmap([[1, 2], [3, 4]], ax=axes[0])
sns.heatmap([[1, 2], [3, 9]], ax=axes[1])  # each call autoscales on its own

report = check_heatmaps(axes, compare=["limits"])
print(report.status)  # DIFFERENCES_FOUND
print(report.issues[0].details)  # ('Heatmap 1: 1 to 4', 'Heatmap 2: 1 to 9')
```

Seaborn's `center=` argument does not store a centered normalization. It builds a new, unnamed
colormap from the data range and keeps a plain `Normalize`. The library reports what the artist
actually holds. Two such colormaps are compared by their colors: if the colors differ, you get
`COLORMAP_MISMATCH` with "same name, different colors". The original Seaborn arguments are never
guessed from the plot.

## Comparing color ranges

```python
import matplotlib.pyplot as plt
from wisen_heatmapguard import check_heatmaps

fig, axes = plt.subplots(1, 2)
axes[0].imshow([[0, 1]], vmin=0, vmax=1.0)
axes[1].imshow([[0, 1]], vmin=0, vmax=1.0000001)

print(check_heatmaps(axes, compare=["limits"]).status)  # DIFFERENCES_FOUND
print(check_heatmaps(axes, compare=["limits"], rtol=1e-6).status)  # CONSISTENT
```

`rtol` and `atol` work as in `math.isclose` (defaults `rtol=1e-9`, `atol=0.0`, so very small limits
are not treated as zero). Negative tolerances, NaN, infinity and non-numbers raise an error.

Limits that are not set, such as a norm created without `vmin` and `vmax` that has never been
autoscaled, are reported as `MISSING_COLOR_LIMITS`. They are never read as zero, and the library
never autoscales them to find out. Infinite or NaN limits are reported the same way.

## Comparing normalization methods

```python
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from wisen_heatmapguard import check_heatmaps

fig, axes = plt.subplots(1, 2)
axes[0].imshow([[1, 100]], norm=LogNorm(vmin=1, vmax=100))
axes[1].imshow([[1, 100]], vmin=1, vmax=100)

for issue in check_heatmaps(axes, compare=["normalization"]).issues:
    print(issue.code)
    print("\n".join(issue.details))
```

```text
NORMALIZATION_TYPE_MISMATCH
Heatmap 1: LogNorm
Heatmap 2: Normalize
```

The recognized built-in classes, and the public attributes compared for each:

| Class | Parameters compared |
| --- | --- |
| `Normalize` | `clip` |
| `LogNorm` | `clip` |
| `SymLogNorm` | `linthresh`, `clip` |
| `AsinhNorm` | `linear_width`, `clip` |
| `PowerNorm` | `gamma`, `clip` |
| `TwoSlopeNorm` | `vcenter` (center) |
| `CenteredNorm` | `vcenter` (center), `halfrange`, `clip` |
| `BoundaryNorm` | `boundaries`, `ncolors`, `extend`, `clip` |
| `NoNorm` | none |
| `FuncNorm` | recognized, but its functions cannot be compared |

`vmin` and `vmax` belong to the limit check. A `CenteredNorm` `halfrange` difference is a limit
difference too, so it is reported once, as limits, when both checks run. A custom normalization
class, including a subclass of a built-in one, is named by its full class name. Its parameters are
reported as `UNSUPPORTED_NORMALIZATION`, never guessed. When heatmaps share one norm object, their
mapping is identical by construction, and that is accepted for any class.

A matching class name with matching parameters still does not prove identical color mapping. Some
settings, such as the `SymLogNorm` `base` and `linscale`, are not available through public
attributes and are not compared.

### Center differences

```python
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
from wisen_heatmapguard import check_heatmaps

fig, axes = plt.subplots(1, 2)
axes[0].imshow([[-50, 80]], cmap="RdBu", norm=TwoSlopeNorm(vcenter=0, vmin=-100, vmax=100))
axes[1].imshow([[-50, 80]], cmap="RdBu", norm=TwoSlopeNorm(vcenter=50, vmin=-100, vmax=100))

issue = check_heatmaps(axes, compare=["normalization"]).issues[0]
print(issue.code)
print("\n".join(issue.details))
print(issue.message)
```

```text
NORMALIZATION_CENTER_MISMATCH
Heatmap 1: TwoSlopeNorm(vcenter=0)
Heatmap 2: TwoSlopeNorm(vcenter=50)
The heatmaps use different normalization center values, so the color at the middle of the colormap marks a different value in each.
```

## Comparing colormaps

```python
import matplotlib.pyplot as plt
from wisen_heatmapguard import check_heatmaps

fig, axes = plt.subplots(1, 3)
for ax, cmap in zip(axes, ["RdBu", "RdBu_r", "viridis"]):
    ax.imshow([[0, 1]], cmap=cmap)

issue = check_heatmaps(axes, compare=["colormap"]).issues[0]
print("\n".join(issue.details))
print(issue.message)
```

```text
Heatmap 1: RdBu
Heatmap 2: RdBu_r
Heatmap 3: viridis
These heatmaps use different colormaps. Heatmap 2 uses 'RdBu_r', the reversed form of 'RdBu' in Heatmap 1. They mix colormap kinds: Heatmap 1 is diverging, Heatmap 2 is diverging, Heatmap 3 is sequential.
```

How colormaps are compared, in order:

1. The same colormap object always matches.
2. Different names, or a different number of colors (as with `plt.get_cmap("viridis", 5)`), are a
   `COLORMAP_MISMATCH`.
3. Two `ListedColormap`s with the same name are compared by their listed colors.
4. Two colormaps registered with Matplotlib under that name are taken to match by name.
5. Anything else, such as two custom `LinearSegmentedColormap`s that share a name, is reported as
   `UNVERIFIABLE_COLORMAP`. A shared name does not prove the colors are the same.

The colors for bad, over and under values are not compared. The "sequential" and "diverging" kinds
come from Matplotlib's colormap guide, plus Seaborn's named colormaps. They are used only to explain
a difference.

## Colorbar consistency

```python
import matplotlib.pyplot as plt
from wisen_heatmapguard import check_heatmaps

fig, axes = plt.subplots(1, 2)
left = axes[0].imshow([[0, 30]], vmin=0, vmax=30)
right = axes[1].imshow([[32, 86]], vmin=32, vmax=86)
fig.colorbar(left, ax=axes[0], label="Temperature (°C)")
fig.colorbar(right, ax=axes[1], label="Temperature (°F)")

issue = check_heatmaps(axes, compare=["colorbar"]).issues[0]
print(issue.code)
print("\n".join(issue.details))
```

```text
COLORBAR_LABEL_MISMATCH
Heatmap 1: Temperature (°C)
Heatmap 2: Temperature (°F)
```

Colorbars are linked to heatmaps only through public Matplotlib relationships:

- A heatmap has a colorbar when `fig.colorbar()` was made from it, or from another heatmap that
  shares its norm object and colormap.
- A heatmap has no colorbar when the figure holds no colorbar that could stand for it.
- Otherwise the state is unknown and reported as `UNRESOLVED_COLORBAR`. This covers a colorbar made
  from a standalone `ScalarMappable`, or from another heatmap whose settings are equal but whose
  norm is a separate object. The library does not guess.

A missing colorbar can be intentional, so `COLORBAR_PRESENCE_MISMATCH` is a warning, not an error.
Ticks and formatters are not checked. To make a shared colorbar verifiable, give the heatmaps one
norm object:

```python
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from wisen_heatmapguard import check_heatmaps

shared = Normalize(vmin=0, vmax=40)
fig, axes = plt.subplots(1, 3)
images = [ax.imshow([[10, 40]], cmap="viridis", norm=shared) for ax in axes]
fig.colorbar(images[0], ax=axes, label="Visitors")

print(check_heatmaps(axes).status)  # CONSISTENT
```

## Grouped heatmap comparison

When one figure shows several quantities, compare each quantity's heatmaps among themselves only:

```python
import matplotlib.pyplot as plt
from wisen_heatmapguard import check_groups

fig, axes = plt.subplots(2, 2)
for ax in axes[0]:
    ax.imshow([[0, 500]], cmap="Blues", vmin=0, vmax=500)
axes[1, 0].imshow([[0, 9000]], cmap="Greens", vmin=0, vmax=10000)
axes[1, 1].imshow([[0, 9000]], cmap="Greens", vmin=0, vmax=9000)

report = check_groups({"sales": axes[0], "revenue": axes[1]}, compare=["limits", "colormap"])
print(report.status)  # DIFFERENCES_FOUND
print(report.groups["sales"].status)  # CONSISTENT
print(report.groups["revenue"].issues[0].code)  # COLOR_LIMIT_MISMATCH
print(report.summary)  # 2 groups checked, overall DIFFERENCES_FOUND (CONSISTENT: sales; DIFFERENCES_FOUND: revenue).
```

Group order and names are kept, and every issue carries its `group` name. Heatmap indices count
from zero within each group. A group with one heatmap is `NOT_COMPARABLE` and does not affect the
overall result. An empty group is reported as `EMPTY_HEATMAP_GROUP`. Groups are never inferred from
titles.

## Interpreting diagnostics

### Status

Statuses are listed in order of precedence. The first one that applies wins.

| Status | Meaning |
| --- | --- |
| `NOT_COMPARABLE` | Fewer than two heatmaps could be inspected. |
| `DIFFERENCES_FOUND` | At least one confirmed difference. Some properties may also be unchecked; see `report.is_complete`. |
| `INCOMPLETE` | No differences found, but some requested properties could not be checked. |
| `CONSISTENT` | Every requested check ran and everything matched. |

For `check_groups()`, the overall status is `DIFFERENCES_FOUND` if any group has differences. It is
`INCOMPLETE` if any group is incomplete, empty or has errors, `NOT_COMPARABLE` if every group is,
and `CONSISTENT` otherwise.

### Severity

- **INFO**: for your information. Examples: only one heatmap was given, or a property cannot be
  verified (`UNVERIFIABLE_COLORMAP`, `UNSUPPORTED_NORMALIZATION`, `UNRESOLVED_COLORBAR`).
- **WARNING**: an observable difference to review. Every `*_MISMATCH` code is a warning, never an
  error, because the difference may be intentional.
- **ERROR**: a requested check could not run for a heatmap: no supported heatmap, several
  candidates, missing limits, or an empty group. Invalid arguments raise `TypeError` or
  `ValueError` instead.

### Issue codes

| Code | Severity | Meaning |
| --- | --- | --- |
| `COLOR_LIMIT_MISMATCH` | WARNING | `vmin`/`vmax` differ beyond the tolerance |
| `NORMALIZATION_TYPE_MISMATCH` | WARNING | Different normalization classes |
| `NORMALIZATION_CENTER_MISMATCH` | WARNING | Different `vcenter` |
| `NORMALIZATION_PARAMETER_MISMATCH` | WARNING | Same class, other parameters differ |
| `COLORMAP_MISMATCH` | WARNING | Different colormap name, color count or listed colors |
| `COLORBAR_PRESENCE_MISMATCH` | WARNING | Some heatmaps have a colorbar, some do not |
| `COLORBAR_LABEL_MISMATCH` | WARNING | Colorbar labels differ |
| `MISSING_COLOR_LIMITS` | ERROR | Limits unset or not finite |
| `AMBIGUOUS_HEATMAP_ARTIST` | ERROR | An axes holds several heatmap artists |
| `UNSUPPORTED_HEATMAP_TYPE` | ERROR | No supported heatmap: lines, scatter, contours, RGB images, 3-D or map projections, colorbar axes |
| `EMPTY_HEATMAP_GROUP` | ERROR | A group has no heatmaps |
| `UNSUPPORTED_NORMALIZATION` | INFO | The normalization's parameters cannot be read |
| `UNVERIFIABLE_COLORMAP` | INFO | Same name, but the colors cannot be compared |
| `UNRESOLVED_COLORBAR` | INFO | A colorbar may stand for the heatmap, but cannot be linked to it |
| `INSUFFICIENT_HEATMAPS` | INFO | Fewer than two heatmaps to compare |

Each underlying difference produces one issue, however many heatmaps are involved. The first
heatmap that could be inspected is the reference: `expected` holds its value, and `actual` maps the
index of each differing heatmap to its value. Messages number heatmaps from 1, and add the axes
title when there is one; `heatmap_indices` count from 0. Issues come in a fixed order: lookup
problems first, then limits, normalization, colormap and colorbar.

### Reports and JSON

```python
import json
import matplotlib.pyplot as plt
from wisen_heatmapguard import check_heatmaps

fig, axes = plt.subplots(1, 2)
axes[0].imshow([[0, 1]], cmap="viridis")
axes[1].imshow([[0, 1]], cmap="plasma")
report = check_heatmaps(axes)

data = json.loads(report.to_json())  # or report.to_json("report.json") to also write a file
print(data["status"])  # DIFFERENCES_FOUND
print(data["issues"][0]["code"])  # COLORMAP_MISMATCH
print(data["heatmaps"][1]["cmap"])  # plasma
print(report.has_warnings, report.has_errors)  # True False
```

Reports contain only plain values: no figures, artists or data arrays. NaN and infinite limits are
written to JSON as the strings `"nan"` and `"inf"`.

### In tests and CI

```python
import matplotlib.pyplot as plt
from wisen_heatmapguard import HeatmapConsistencyError, assert_heatmaps_consistent

fig, axes = plt.subplots(1, 2)
axes[0].imshow([[0, 1]], vmin=0, vmax=1)
axes[1].imshow([[0, 2]])  # autoscaled to 0..2

try:
    assert_heatmaps_consistent(axes)
except HeatmapConsistencyError as error:
    print(error.report.status)  # DIFFERENCES_FOUND
```

`HeatmapConsistencyError` is an `AssertionError`, so pytest shows the full text report.
`allow_incomplete=True` also lets an `INCOMPLETE` status pass.

## Public API reference

| Name | Description |
| --- | --- |
| `check_heatmaps(heatmaps, compare=None, *, rtol=1e-9, atol=0.0)` | Compare heatmaps. Returns `HeatmapReport`. |
| `check_groups(groups, compare=None, *, rtol=1e-9, atol=0.0)` | Compare within each named group. Returns `HeatmapGroupReport`. |
| `assert_heatmaps_consistent(heatmaps, compare=None, *, rtol, atol, allow_incomplete=False)` | Raise `HeatmapConsistencyError` unless consistent. Returns the report. |
| `inspect_heatmap(target, *, mappable=None)` | Metadata of one heatmap. Returns `HeatmapInfo`. |
| `find_heatmaps(ax_or_figure)` | List the supported heatmap artists. |
| `CHECKS` | `("limits", "normalization", "colormap", "colorbar")` |
| `HEATMAP_TYPES`, `KNOWN_NORMALIZATIONS` | Supported artist classes and recognized norm classes |
| `IssueCode`, `Severity`, `Status` | String enums (`report.status == "CONSISTENT"` works) |
| `HeatmapLookupError` | A `ValueError` raised by `inspect_heatmap()`; its `code` is the matching `IssueCode` |

| Type | Fields and members |
| --- | --- |
| `HeatmapInfo` | `index`, `title`, `artist_type`, `vmin`, `vmax`, `cmap`, `cmap_colors`, `cmap_category`, `norm_type`, `norm_parameters`, `norm_supported`, `has_colorbar`, `colorbar_label`, `label`, `to_dict()` |
| `HeatmapIssue` | `code`, `severity`, `heatmap_indices`, `property_name`, `message`, `recommendation`, `details`, `expected`, `actual`, `group`, `to_dict()`, `format()` |
| `HeatmapReport` | `status`, `heatmaps_checked`, `checks_performed`, `issues`, `summary`, `heatmaps`, `group`, `has_errors`, `has_warnings`, `is_complete`, `codes`, `to_dict()`, `to_json(path=None)`, `format()` |
| `HeatmapGroupReport` | `status`, `groups`, `checks_performed`, `summary`, `issues`, `heatmaps_checked`, plus the same properties and methods |

In `HeatmapInfo`, `None` means unknown. `has_colorbar` is `True`, `False` or `None` (cannot be
told). `colorbar_label` is `""` for a colorbar without a label.

## Performance

The library reads a handful of attributes per heatmap: the limits, norm, colormap, colorbar and
title. It also reads the data array's number of dimensions, to tell RGB images apart, without
copying the array. It does not render, rasterize, compare pixels, scan data values or keep figures
alive after a check. Each figure is scanned once per call for colorbars. Comparisons run against
the first heatmap, so a check grows linearly with the number of heatmaps. A 36-panel grid of
200×200 images takes milliseconds.

## Known limitations

- Supported artists: `AxesImage` (`imshow`, including `NonUniformImage` and `PcolorImage`),
  `QuadMesh` (`pcolormesh`, `sns.heatmap`) and `PolyQuadMesh` (`pcolor`, Matplotlib 3.8+). These
  are not supported: contour sets, scatter plots, 3-D axes, map projections such as Mollweide or
  Cartopy, and custom renderers. Only rectilinear and polar axes are inspected.
- Colormaps are compared by name and color count, and by listed colors when both are
  `ListedColormap`s. Bad, over and under colors are not compared.
- Normalization parameters are only those exposed as public attributes (see the table above).
  Custom norm classes and `FuncNorm` cannot be compared, except when they are the same object.
- A colorbar made from a standalone `ScalarMappable` on an axes you created yourself (`cax=`)
  cannot be detected. Colorbars made with `fig.colorbar(..., ax=...)` can. Colorbar ticks and
  formatters are not checked.
- The library compares what the artists hold now. If you change limits later, or Matplotlib
  autoscales at draw time, check again after that.
- Whether a difference is intentional is your call. The library cannot know what the heatmaps mean.

## Privacy and security

The library makes no network requests, sends no telemetry, starts no background threads and writes
no files, except when you pass a path to `to_json()`. It does not change `rcParams`, styles or any
figure, and it never calls `show()`, `draw()`, `savefig()` or `close()`. Reports contain only
metadata: titles, colorbar labels, colormap names and numeric settings, and never data values.
Remember that titles and labels end up in any JSON report you share.

## Supported versions

Python 3.10 to 3.13 and Matplotlib 3.7 or later. Version 0.1.0 was tested locally with Python 3.13,
Matplotlib 3.11 and Seaborn 0.13. CI runs Python 3.10 to 3.13 and the oldest supported Matplotlib.

## Who uses it

Wisen IT Solutions uses this package when guiding students through IEEE
[data science projects](https://projectcentersinchennai.co.in/ieee-domains/cse/data-science-projects-for-final-year/)
and
[machine learning projects](https://projectcentersinchennai.co.in/ieee-domains/cse/machine-learning-projects-for-final-year/),
where results are often shown as side-by-side heatmaps.

We also teach Python in our
[Corporate Python Training](https://pythontrainingcourses.com/corporate-python-training/),
[Python Online Training](https://pythontrainingcourses.com/python-training/) and
[Python Full Stack Developer Course](https://www.javascripttrainingcourses.com/full-stack/python-full-stack-course/).
For the plotting libraries this package checks, see our
[Matplotlib Course](https://pythontrainingcourses.com/data-visualization/matplotlib-training/ "Matplotlib Course")
and
[Seaborn Course](https://pythontrainingcourses.com/data-visualization/seaborn-training/ "Seaborn Course").

## Support

For questions, bug reports or feature requests, email
[info@wisenitsolutions.com](mailto:info@wisenitsolutions.com). Please include your
`wisen-heatmapguard`, Matplotlib and (if used) Seaborn versions, and a short code sample that shows
the problem.

## Authors and license

Kannan Wisen (Kannan Subash) and Gym Prathap,
[Wisen IT Solutions](https://pythontrainingcourses.com), Chennai, India.

Released under the MIT License. See the `LICENSE` file.
