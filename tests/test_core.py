import json

import matplotlib.pyplot as plt
import numpy as np
import pytest
from conftest import DATA, snapshot
from matplotlib.colors import LogNorm, Normalize

import wisen_heatmapguard as hg
from wisen_heatmapguard import (
    HeatmapConsistencyError,
    IssueCode,
    Severity,
    Status,
    assert_heatmaps_consistent,
    check_heatmaps,
)


def test_public_api():
    assert hg.__version__ == "0.1.0"
    for name in hg.__all__:
        assert hasattr(hg, name)


def test_prompt_example(pair):
    _, axes = pair
    axes[0].imshow(DATA, cmap="viridis", vmin=0, vmax=100)
    axes[1].imshow(DATA, cmap="viridis", vmin=10, vmax=40)
    report = check_heatmaps(axes)
    assert report.status is Status.DIFFERENCES_FOUND
    assert report.codes == (IssueCode.COLOR_LIMIT_MISMATCH,)
    issue = report.issues[0]
    assert issue.severity is Severity.WARNING
    assert issue.heatmap_indices == (0, 1)
    assert issue.details == ("Heatmap 1: 0 to 100", "Heatmap 2: 10 to 40")
    assert issue.expected == [0.0, 100.0]
    assert issue.actual == {1: [10.0, 40.0]}
    assert report.has_warnings and not report.has_errors
    assert "COLOR_LIMIT_MISMATCH" in report.summary


def test_consistent(pair):
    _, axes = pair
    for ax in axes:
        ax.imshow(DATA, cmap="magma", vmin=0, vmax=50)
    report = check_heatmaps(axes)
    assert report.status is Status.CONSISTENT
    assert report.issues == ()
    assert report.is_complete
    assert report.summary.endswith("no differences found.")
    assert report.heatmaps_checked == 2
    assert report.checks_performed == hg.CHECKS


def test_status_precedence_differences_over_incomplete(pair):
    fig, axes = pair
    a = axes[0].imshow(DATA, cmap="viridis", vmin=0, vmax=1)
    axes[1].imshow(DATA, cmap="plasma", vmin=0, vmax=1)
    fig.colorbar(plt.cm.ScalarMappable(norm=a.norm, cmap="viridis"), ax=axes)
    report = check_heatmaps(axes)
    assert report.status is Status.DIFFERENCES_FOUND
    assert IssueCode.UNRESOLVED_COLORBAR in report.codes
    assert not report.is_complete
    assert "Not fully checked: UNRESOLVED_COLORBAR" in report.summary


def test_incomplete_status(pair):
    fig, axes = pair
    for ax in axes:
        ax.imshow(DATA, cmap="viridis", vmin=0, vmax=1)
    fig.colorbar(plt.cm.ScalarMappable(norm=Normalize(0, 1), cmap="viridis"), ax=axes)
    report = check_heatmaps(axes)
    assert report.status is Status.INCOMPLETE
    assert "could not be checked" in report.summary


def test_accepts_figure_ndarray_artists_and_single_axes():
    fig, axes = plt.subplots(2, 2)
    images = [ax.imshow(DATA, vmin=0, vmax=40) for ax in axes.flat]
    fig.colorbar(images[0], ax=axes)
    assert check_heatmaps(axes).heatmaps_checked == 4  # 2D array is flattened
    by_figure = check_heatmaps(fig)  # colorbar axes skipped
    assert by_figure.heatmaps_checked == 4
    assert check_heatmaps(images).heatmaps_checked == 4
    assert check_heatmaps(tuple(axes.flat)).heatmaps_checked == 4
    single = check_heatmaps(axes[0, 0])
    assert single.status is Status.NOT_COMPARABLE
    assert single.codes == (IssueCode.INSUFFICIENT_HEATMAPS,)
    assert single.issues[0].severity is Severity.INFO


def test_compare_selection(pair):
    _, axes = pair
    axes[0].imshow(DATA, cmap="viridis", vmin=0, vmax=1)
    axes[1].imshow(DATA, cmap="plasma", vmin=0, vmax=2)
    assert check_heatmaps(axes, compare="colormap").codes == (IssueCode.COLORMAP_MISMATCH,)
    assert check_heatmaps(axes, compare=["limits"]).codes == (IssueCode.COLOR_LIMIT_MISMATCH,)
    report = check_heatmaps(axes, compare=["colormap", "limits", "limits"])
    assert report.checks_performed == ("limits", "colormap")
    assert report.codes == (IssueCode.COLOR_LIMIT_MISMATCH, IssueCode.COLORMAP_MISMATCH)


@pytest.mark.parametrize(
    "compare, error",
    [
        ("bogus", ValueError),
        ([], ValueError),
        ([1], TypeError),
        (5, TypeError),
        (["limits", "x"], ValueError),
    ],
)
def test_invalid_compare(pair, compare, error):
    _, axes = pair
    with pytest.raises(error):
        check_heatmaps(axes, compare=compare)


@pytest.mark.parametrize(
    "kwargs, error",
    [
        ({"rtol": -1}, ValueError),
        ({"atol": float("nan")}, ValueError),
        ({"rtol": float("inf")}, ValueError),
        ({"rtol": "0.1"}, TypeError),
        ({"atol": True}, TypeError),
        ({"atol": None}, TypeError),
    ],
)
def test_invalid_tolerance(pair, kwargs, error):
    _, axes = pair
    with pytest.raises(error):
        check_heatmaps(axes, **kwargs)


@pytest.mark.parametrize("value", [None, 5, "axes", b"x", {"a": 1}])
def test_invalid_heatmaps_argument(value):
    with pytest.raises(TypeError):
        check_heatmaps(value)


def test_invalid_item_names_position(pair):
    _, axes = pair
    with pytest.raises(TypeError, match="item 1"):
        check_heatmaps([axes[0], "nope"])


def test_empty_sequence_raises():
    with pytest.raises(ValueError, match="at least one"):
        check_heatmaps([])


def test_to_dict_and_json(pair, tmp_path):
    _, axes = pair
    axes[0].imshow(DATA, norm=LogNorm(1, 100))
    axes[1].imshow(DATA, vmin=1, vmax=100)
    report = check_heatmaps(axes)
    path = tmp_path / "report.json"
    text = report.to_json(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data == json.loads(text) == report.to_dict()
    assert data["status"] == "DIFFERENCES_FOUND"
    assert data["issues"][0]["code"] == "NORMALIZATION_TYPE_MISMATCH"
    assert data["issues"][0]["expected"] == "LogNorm"
    assert data["issues"][0]["actual"] == {"1": "Normalize"}
    assert data["heatmaps"][0]["norm_type"] == "LogNorm"
    assert "AxesImage object" not in text and "array" not in text


def test_json_with_non_finite_limits(pair):
    _, axes = pair
    a = axes[0].imshow(DATA, vmin=0, vmax=1)
    axes[1].imshow(DATA, vmin=0, vmax=1)
    a.norm.vmax = np.inf  # test setup, not library code
    data = json.loads(check_heatmaps(axes).to_json())
    assert data["heatmaps"][0]["vmax"] == "inf"
    assert data["issues"][0]["code"] == "MISSING_COLOR_LIMITS"


def test_format_text(pair):
    _, axes = pair
    axes[0].imshow(DATA, cmap="viridis", vmin=0, vmax=100)
    axes[1].imshow(DATA, cmap="viridis", vmin=10, vmax=40)
    text = str(check_heatmaps(axes))
    assert text.startswith("wisen-heatmapguard Report")
    assert "Status: DIFFERENCES_FOUND" in text
    assert "[COLOR_LIMIT_MISMATCH] WARNING" in text
    assert text.endswith("No plots were modified.")


def test_deterministic_output():
    def build():
        fig, axes = plt.subplots(1, 3)
        axes[0].imshow(DATA, cmap="viridis", vmin=0, vmax=100)
        axes[1].imshow(DATA, cmap="plasma", vmin=20, vmax=80)
        axes[2].imshow(DATA, cmap="viridis", norm=LogNorm(1, 100))
        return check_heatmaps(axes).to_json()

    assert build() == build()


def test_read_only(pair):
    fig, axes = pair
    a = axes[0].imshow(DATA, cmap="viridis", vmin=0, vmax=100)
    axes[1].pcolormesh(DATA, cmap="RdBu_r", norm=LogNorm(1, 50))
    fig.colorbar(a, ax=axes[0], label="T")
    axes[0].set_title("A")
    fig.canvas.draw()
    before = snapshot(fig)
    check_heatmaps(axes)
    check_heatmaps(fig)
    hg.inspect_heatmap(axes[0])
    hg.find_heatmaps(fig)
    hg.check_groups({"g": axes})
    assert snapshot(fig) == before


def test_assert_helper(pair):
    _, axes = pair
    axes[0].imshow(DATA, vmin=0, vmax=1)
    axes[1].imshow(DATA, vmin=0, vmax=1)
    assert assert_heatmaps_consistent(axes).status is Status.CONSISTENT
    axes[1].images[0].set_clim(0, 2)  # test setup
    with pytest.raises(HeatmapConsistencyError) as info:
        assert_heatmaps_consistent(axes)
    assert isinstance(info.value, AssertionError)
    assert info.value.report.status is Status.DIFFERENCES_FOUND
    assert "COLOR_LIMIT_MISMATCH" in str(info.value)


def test_assert_helper_incomplete(pair):
    fig, axes = pair
    for ax in axes:
        ax.imshow(DATA, vmin=0, vmax=1)
    fig.colorbar(plt.cm.ScalarMappable(norm=Normalize(0, 1)), ax=axes)
    with pytest.raises(HeatmapConsistencyError):
        assert_heatmaps_consistent(axes)
    report = assert_heatmaps_consistent(axes, allow_incomplete=True)
    assert report.status is Status.INCOMPLETE
    with pytest.raises(HeatmapConsistencyError):
        assert_heatmaps_consistent(axes[0])
