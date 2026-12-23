import json

import matplotlib.pyplot as plt
import pytest
from conftest import DATA

from wisen_heatmapguard import IssueCode, Severity, Status, check_groups


@pytest.fixture
def four():
    fig, axes = plt.subplots(2, 2)
    axes = list(axes.flat)
    axes[0].imshow(DATA, cmap="viridis", vmin=0, vmax=100)
    axes[1].imshow(DATA, cmap="viridis", vmin=0, vmax=100)
    axes[2].imshow(DATA, cmap="plasma", vmin=0, vmax=5)
    axes[3].imshow(DATA, cmap="magma", vmin=0, vmax=9)
    return fig, axes


def test_groups_compare_only_within_group(four):
    _, axes = four
    report = check_groups(
        {"sales": [axes[0], axes[1]], "revenue": [axes[2], axes[3]]}, compare=["limits", "colormap"]
    )
    assert list(report.groups) == ["sales", "revenue"]
    assert report.groups["sales"].status is Status.CONSISTENT
    revenue = report.groups["revenue"]
    assert revenue.codes == (IssueCode.COLOR_LIMIT_MISMATCH, IssueCode.COLORMAP_MISMATCH)
    assert all(i.group == "revenue" for i in revenue.issues)
    assert revenue.issues[0].heatmap_indices == (0, 1)  # positions inside the group
    assert report.status is Status.DIFFERENCES_FOUND
    assert report.heatmaps_checked == 4
    assert report.issues == revenue.issues
    assert report.checks_performed == ("limits", "colormap")
    assert "DIFFERENCES_FOUND: revenue" in report.summary
    assert report.has_warnings and not report.has_errors


def test_single_heatmap_group(four):
    _, axes = four
    report = check_groups({"sales": axes[:2], "solo": [axes[2]]})
    assert report.groups["solo"].status is Status.NOT_COMPARABLE
    assert report.groups["solo"].codes == (IssueCode.INSUFFICIENT_HEATMAPS,)
    assert report.status is Status.CONSISTENT


def test_all_single_groups():
    fig, axes = plt.subplots(1, 2)
    for ax in axes:
        ax.imshow(DATA)
    report = check_groups({"a": [axes[0]], "b": [axes[1]]})
    assert report.status is Status.NOT_COMPARABLE


def test_empty_group(four):
    _, axes = four
    report = check_groups({"sales": axes[:2], "empty": []})
    empty = report.groups["empty"]
    assert empty.codes == (IssueCode.EMPTY_HEATMAP_GROUP,)
    assert empty.issues[0].severity is Severity.ERROR
    assert empty.issues[0].group == "empty"
    assert report.status is Status.INCOMPLETE
    assert report.has_errors


def test_group_with_figure():
    fig, axes = plt.subplots(1, 2)
    for ax in axes:
        ax.imshow(DATA, vmin=0, vmax=1)
    empty_fig = plt.figure()
    report = check_groups({"fig": fig, "none": empty_fig})
    assert report.groups["fig"].status is Status.CONSISTENT
    assert "figure" in report.groups["none"].issues[0].message


def test_group_with_broken_member(four):
    fig, axes = four
    blank = fig.add_axes((0, 0, 0.1, 0.1))
    report = check_groups({"g": [axes[0], axes[1], blank]})
    assert report.groups["g"].codes == (IssueCode.UNSUPPORTED_HEATMAP_TYPE,)
    assert report.status is Status.INCOMPLETE


def test_group_json_and_text(four):
    _, axes = four
    report = check_groups({"sales": axes[:2], "revenue": axes[2:]})
    data = json.loads(report.to_json())
    assert list(data["groups"]) == ["sales", "revenue"]
    assert data["groups"]["revenue"]["issues"][0]["group"] == "revenue"
    text = report.format()
    assert "== revenue: DIFFERENCES_FOUND (2 heatmaps) ==" in text
    assert "== sales: CONSISTENT (2 heatmaps) ==" in text
    assert str(report) == text


@pytest.mark.parametrize(
    "groups, error",
    [
        ([], TypeError),
        ({}, ValueError),
        ({1: []}, TypeError),
        ({"": []}, TypeError),
        ({"a": "x"}, TypeError),
    ],
)
def test_group_argument_errors(groups, error):
    with pytest.raises(error):
        check_groups(groups)


def test_group_validates_compare_and_tolerance(four):
    _, axes = four
    with pytest.raises(ValueError):
        check_groups({"a": axes}, compare="nope")
    with pytest.raises(ValueError):
        check_groups({"a": axes}, rtol=-1)
