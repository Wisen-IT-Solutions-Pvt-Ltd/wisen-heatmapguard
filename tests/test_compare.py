import matplotlib.pyplot as plt
import numpy as np
import pytest
from conftest import DATA
from matplotlib.colors import LinearSegmentedColormap, ListedColormap

from wisen_heatmapguard import IssueCode, Severity, Status, check_heatmaps


def limits_report(*pairs, **kwargs):
    fig, axes = plt.subplots(1, len(pairs))
    for ax, (lo, hi) in zip(axes, pairs):
        ax.imshow(DATA, vmin=lo, vmax=hi)
    return check_heatmaps(axes, compare=["limits"], **kwargs)


# --- limits -----------------------------------------------------------------


@pytest.mark.parametrize(
    "pairs, mismatch",
    [
        (((0, 100), (0, 100)), False),
        (((0, 100), (5, 100)), True),
        (((0, 100), (0, 99)), True),
        (((0, 100), (10, 40)), True),
        (((-50, -10), (-50, -10)), False),
        (((-50, -10), (-40, 10)), True),
        (((0.25, 0.75), (0.25, 0.75)), False),
        (((0.25, 0.75), (0.25, 0.7501)), True),
        (((1e-12, 2e-12), (1e-12, 3e-12)), True),  # tiny values are not lost to atol
        (((1e15, 2e15), (1e15, 2e15)), False),
        (((1e15, 2e15), (1e15, 2.1e15)), True),
        (((5, 5), (5, 5)), False),  # degenerate range
        (((5, 5), (5, 6)), True),
    ],
)
def test_limits(pairs, mismatch):
    report = limits_report(*pairs)
    assert (IssueCode.COLOR_LIMIT_MISMATCH in report.codes) is mismatch
    assert report.status is (Status.DIFFERENCES_FOUND if mismatch else Status.CONSISTENT)


def test_limit_tolerance():
    pairs = ((0, 1.0), (0, 1.0 + 1e-7))
    assert IssueCode.COLOR_LIMIT_MISMATCH in limits_report(*pairs).codes
    assert limits_report(*pairs, rtol=1e-6).status is Status.CONSISTENT
    assert limits_report((0, 1), (1e-10, 1), atol=1e-9).status is Status.CONSISTENT
    assert limits_report((0, 1), (1e-10, 1)).status is Status.DIFFERENCES_FOUND


def test_one_issue_for_many_heatmaps():
    report = limits_report((0, 1), (0, 2), (0, 1), (0, 3))
    assert report.codes == (IssueCode.COLOR_LIMIT_MISMATCH,)
    issue = report.issues[0]
    assert issue.heatmap_indices == (0, 1, 2, 3)
    assert issue.actual == {1: [0.0, 2.0], 3: [0.0, 3.0]}
    assert len(issue.details) == 4


def test_missing_limits_reported_not_invented():
    fig, axes = plt.subplots(1, 3)
    for ax in axes:
        ax.imshow(DATA, vmin=0, vmax=1)
    axes[2].images[0].norm.vmin = None  # test setup: an unresolved limit
    report = check_heatmaps(axes, compare="limits")
    assert report.codes == (IssueCode.MISSING_COLOR_LIMITS,)
    issue = report.issues[0]
    assert issue.severity is Severity.ERROR
    assert issue.heatmap_indices == (2,)
    assert "vmin=None" in issue.details[0]
    assert report.status is Status.INCOMPLETE
    assert axes[2].images[0].norm.vmin is None


def test_non_finite_limits():
    fig, axes = plt.subplots(1, 2)
    for ax in axes:
        ax.imshow(DATA, vmin=0, vmax=1)
    axes[0].images[0].norm.vmax = float("nan")
    report = check_heatmaps(axes, compare="limits")
    assert report.codes == (IssueCode.MISSING_COLOR_LIMITS,)


# --- colormap ---------------------------------------------------------------


def cmap_report(*cmaps):
    fig, axes = plt.subplots(1, len(cmaps))
    for ax, cmap in zip(axes, cmaps):
        ax.imshow(DATA, cmap=cmap, vmin=0, vmax=1)
    return check_heatmaps(axes, compare="colormap")


def test_same_colormap_name():
    assert cmap_report("viridis", "viridis").status is Status.CONSISTENT
    assert cmap_report("RdBu", "RdBu").status is Status.CONSISTENT


def test_different_colormaps():
    report = cmap_report("viridis", "plasma")
    issue = report.issues[0]
    assert issue.code is IssueCode.COLORMAP_MISMATCH
    assert issue.details == ("Heatmap 1: viridis", "Heatmap 2: plasma")
    assert issue.message == "These heatmaps use different colormaps."
    assert issue.expected == "viridis" and issue.actual == {1: "plasma"}


def test_sequential_versus_diverging():
    message = cmap_report("viridis", "coolwarm").issues[0].message
    assert "Heatmap 1 is sequential, Heatmap 2 is diverging" in message


def test_reversed_colormap():
    message = cmap_report("RdBu", "RdBu_r").issues[0].message
    assert "Heatmap 2 uses 'RdBu_r', the reversed form of 'RdBu' in Heatmap 1." in message
    assert "mix colormap kinds" not in message


def test_discrete_colormap_color_count():
    report = cmap_report("viridis", plt.get_cmap("viridis", 5))
    issue = report.issues[0]
    assert issue.code is IssueCode.COLORMAP_MISMATCH
    assert issue.details == ("Heatmap 1: viridis (256 colors)", "Heatmap 2: viridis (5 colors)")


def test_custom_listed_colormaps_compared_by_colors():
    a = ListedColormap(["red", "blue"], name="mine")
    b = ListedColormap(["red", "blue"], name="mine")
    c = ListedColormap(["red", "green"], name="mine")
    assert cmap_report(a, b).status is Status.CONSISTENT
    issue = cmap_report(a, c).issues[0]
    assert issue.code is IssueCode.COLORMAP_MISMATCH
    assert issue.details[1].endswith("(same name, different colors)")


def test_custom_segmented_colormaps_unverifiable():
    a = LinearSegmentedColormap.from_list("mine", ["red", "blue"])
    b = LinearSegmentedColormap.from_list("mine", ["red", "green"])
    report = cmap_report(a, b)
    assert report.codes == (IssueCode.UNVERIFIABLE_COLORMAP,)
    assert report.issues[0].severity is Severity.INFO
    assert report.status is Status.INCOMPLETE
    assert report.heatmaps[0].cmap_category is None


def test_custom_colormap_reusing_builtin_name_unverifiable():
    fake = LinearSegmentedColormap.from_list("viridis", ["red", "blue"])
    report = cmap_report(plt.get_cmap("viridis"), fake)
    assert report.codes == (IssueCode.UNVERIFIABLE_COLORMAP,)
    assert report.status is Status.INCOMPLETE


def test_same_colormap_object_is_consistent():
    shared = LinearSegmentedColormap.from_list("mine", ["red", "blue"])
    assert cmap_report(shared, shared).status is Status.CONSISTENT


def test_mixed_different_and_unverifiable():
    a = LinearSegmentedColormap.from_list("mine", ["red", "blue"])
    b = LinearSegmentedColormap.from_list("mine", ["red", "green"])
    report = cmap_report(a, "plasma", b)
    assert report.codes == (IssueCode.COLORMAP_MISMATCH, IssueCode.UNVERIFIABLE_COLORMAP)
    assert report.issues[1].heatmap_indices == (0, 2)


# --- colorbar ---------------------------------------------------------------


def colorbar_axes(labels):
    """labels: a label string for a colorbar, or False for none."""
    fig, axes = plt.subplots(1, len(labels))
    for i, (ax, label) in enumerate(zip(axes, labels)):
        im = ax.imshow(DATA, vmin=0, vmax=10 + i)  # distinct mappings
        if label is not False:
            fig.colorbar(im, ax=ax, label=label)
    return axes


def test_both_colorbars_matching():
    report = check_heatmaps(colorbar_axes(["T", "T"]), compare="colorbar")
    assert report.status is Status.CONSISTENT


def test_neither_has_colorbar():
    report = check_heatmaps(colorbar_axes([False, False]), compare="colorbar")
    assert report.status is Status.CONSISTENT


def test_only_one_colorbar():
    report = check_heatmaps(colorbar_axes(["T", False]), compare="colorbar")
    assert report.codes == (IssueCode.COLORBAR_PRESENCE_MISMATCH,)
    issue = report.issues[0]
    assert issue.details == ("Heatmap 1: colorbar", "Heatmap 2: no colorbar")
    assert issue.severity is Severity.WARNING


def test_colorbar_labels_differ():
    report = check_heatmaps(colorbar_axes(["Temperature (°C)", "Temperature (°F)", ""]), compare="colorbar")
    assert report.codes == (IssueCode.COLORBAR_LABEL_MISMATCH,)
    issue = report.issues[0]
    assert issue.details[2] == "Heatmap 3: (no label)"
    assert issue.actual == {1: "Temperature (°F)", 2: ""}


def test_unresolvable_colorbar():
    fig, axes = plt.subplots(1, 2)
    for ax in axes:
        ax.imshow(DATA, vmin=0, vmax=1)
    fig.colorbar(plt.cm.ScalarMappable(cmap="viridis"), ax=axes)
    report = check_heatmaps(axes, compare="colorbar")
    assert report.codes == (IssueCode.UNRESOLVED_COLORBAR,)
    assert report.status is Status.INCOMPLETE


def test_shared_colorbar_via_shared_norm_is_consistent():
    from matplotlib.colors import Normalize

    fig, axes = plt.subplots(1, 3)
    norm = Normalize(0, 40)
    images = [ax.imshow(DATA, norm=norm, cmap="viridis") for ax in axes]
    fig.colorbar(images[0], ax=axes, label="Shared")
    assert check_heatmaps(axes).status is Status.CONSISTENT


def test_listed_colors_as_array():
    a = ListedColormap(np.array([[1, 0, 0, 1], [0, 0, 1, 1]]), name="arr")
    b = ListedColormap(["red", "blue"], name="arr")
    assert cmap_report(a, b).status is Status.CONSISTENT


def test_display_keeps_close_values_distinct():
    issue = limits_report((0, 1.0), (0, 1.0000001)).issues[0]
    assert issue.details == ("Heatmap 1: 0 to 1", "Heatmap 2: 0 to 1.0000001")
    rounded = limits_report((0, 20.882378), (0, 79.705790)).issues[0]
    assert rounded.details == ("Heatmap 1: 0 to 20.8824", "Heatmap 2: 0 to 79.7058")
