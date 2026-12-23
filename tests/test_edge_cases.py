import matplotlib.pyplot as plt
import numpy as np
from conftest import DATA

from wisen_heatmapguard import IssueCode, Severity, Status, check_heatmaps


def test_empty_figure():
    report = check_heatmaps(plt.figure())
    assert report.status is Status.NOT_COMPARABLE
    assert report.codes == (IssueCode.INSUFFICIENT_HEATMAPS,)
    assert report.heatmaps_checked == 0
    assert "No heatmap was" in report.issues[0].message


def test_figure_without_heatmaps_skips_line_axes():
    fig, axes = plt.subplots(1, 3)
    axes[0].plot([1, 2])
    axes[1].imshow(DATA)
    axes[2].imshow(DATA)
    report = check_heatmaps(fig)
    assert report.heatmaps_checked == 2
    assert report.status is Status.CONSISTENT


def test_axes_without_heatmap_in_list():
    fig, axes = plt.subplots(1, 3)
    axes[0].imshow(DATA)
    axes[1].plot([1, 2])
    axes[2].imshow(DATA)
    report = check_heatmaps(axes)
    assert report.codes == (IssueCode.UNSUPPORTED_HEATMAP_TYPE,)
    issue = report.issues[0]
    assert issue.severity is Severity.ERROR
    assert issue.heatmap_indices == (1,)
    assert report.status is Status.INCOMPLETE
    assert [h.index for h in report.heatmaps] == [0, 2]
    assert report.has_errors


def test_all_axes_fail():
    fig, axes = plt.subplots(1, 2)
    report = check_heatmaps(axes)
    assert report.status is Status.NOT_COMPARABLE
    assert report.codes == (IssueCode.UNSUPPORTED_HEATMAP_TYPE, IssueCode.INSUFFICIENT_HEATMAPS)


def test_multiple_mappables_in_list_and_figure():
    fig, axes = plt.subplots(1, 2)
    axes[0].imshow(DATA)
    axes[0].pcolormesh(DATA)
    axes[1].imshow(DATA)
    for target in (axes, fig):
        report = check_heatmaps(target)
        assert report.codes[0] is IssueCode.AMBIGUOUS_HEATMAP_ARTIST
        assert report.status is Status.NOT_COMPARABLE
    # Passing the artists themselves resolves the ambiguity.
    chosen = [axes[0].images[0], axes[1].images[0]]
    assert check_heatmaps(chosen).status is Status.CONSISTENT


def test_mixed_artist_types_compare():
    fig, axes = plt.subplots(1, 2)
    axes[0].imshow(DATA, vmin=0, vmax=40)
    axes[1].pcolormesh(DATA, vmin=0, vmax=40)
    report = check_heatmaps(axes)
    assert report.status is Status.CONSISTENT
    assert [h.artist_type for h in report.heatmaps] == ["AxesImage", "QuadMesh"]


def test_masked_and_nan_data():
    fig, axes = plt.subplots(1, 2)
    axes[0].imshow(np.ma.masked_less([[1, 2], [3, 4]], 2), vmin=0, vmax=4)
    axes[1].imshow([[np.nan, 2], [3, 4]], vmin=0, vmax=4)
    assert check_heatmaps(axes).status is Status.CONSISTENT


def test_titles_appear_in_details():
    fig, axes = plt.subplots(1, 2)
    axes[0].imshow(DATA, vmin=0, vmax=1)
    axes[1].imshow(DATA, vmin=0, vmax=2)
    axes[0].set_title("2024")
    report = check_heatmaps(axes, compare="limits")
    assert report.issues[0].details == ("Heatmap 1 (2024): 0 to 1", "Heatmap 2: 0 to 2")


def test_same_axes_twice_is_allowed():
    fig, ax = plt.subplots()
    ax.imshow(DATA)
    assert check_heatmaps([ax, ax]).status is Status.CONSISTENT


def test_large_grid_is_fast():
    import time

    fig, axes = plt.subplots(6, 6)
    for i, ax in enumerate(axes.flat):
        ax.imshow(np.zeros((200, 200)), vmin=0, vmax=1 + (i == 5))
    start = time.perf_counter()
    report = check_heatmaps(axes)
    assert time.perf_counter() - start < 2
    assert report.issues[0].actual == {5: [0.0, 2.0]}
