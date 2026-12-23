"""Seaborn integration. Skipped when Seaborn is not installed."""

import matplotlib.pyplot as plt
import numpy as np
import pytest
from conftest import snapshot

from wisen_heatmapguard import IssueCode, Status, check_groups, check_heatmaps, inspect_heatmap

sns = pytest.importorskip("seaborn")

DATA = np.arange(12, dtype=float).reshape(3, 4)


def test_seaborn_heatmap_is_inspected():
    fig, ax = plt.subplots()
    sns.heatmap(DATA, ax=ax, vmin=0, vmax=20, cmap="rocket", cbar_kws={"label": "Count"})
    info = inspect_heatmap(ax)
    assert info.artist_type == "QuadMesh"
    assert (info.vmin, info.vmax) == (0.0, 20.0)
    assert info.cmap == "rocket"
    assert info.cmap_category == "sequential"
    assert info.has_colorbar is True
    assert info.colorbar_label == "Count"


def test_seaborn_with_annotations():
    fig, ax = plt.subplots()
    sns.heatmap(DATA, ax=ax, annot=True, cbar=False)
    info = inspect_heatmap(ax)
    assert info.has_colorbar is False


def test_seaborn_independent_autoscaling_found():
    fig, axes = plt.subplots(1, 2)
    sns.heatmap(DATA, ax=axes[0])
    sns.heatmap(DATA[1:] * 3, ax=axes[1])
    report = check_heatmaps(axes)
    assert report.status is Status.DIFFERENCES_FOUND
    assert report.codes == (IssueCode.COLOR_LIMIT_MISMATCH,)


def test_seaborn_shared_scale_is_consistent():
    fig, axes = plt.subplots(1, 2)
    for ax in axes:
        sns.heatmap(DATA, ax=ax, vmin=0, vmax=12, cmap="mako", cbar_kws={"label": "n"})
    assert check_heatmaps(axes).status is Status.CONSISTENT


def test_seaborn_center_compares_rebuilt_colormaps():
    # seaborn's center= rebuilds the colormap instead of storing a TwoSlopeNorm.
    fig, axes = plt.subplots(1, 3)
    sns.heatmap(DATA, ax=axes[0], vmin=-12, vmax=12, center=0, cmap="vlag")
    sns.heatmap(DATA, ax=axes[1], vmin=-12, vmax=12, center=0, cmap="vlag")
    sns.heatmap(DATA, ax=axes[2], vmin=-12, vmax=12, center=6, cmap="vlag")
    assert inspect_heatmap(axes[0]).norm_type == "Normalize"
    assert check_heatmaps(axes[:2], compare="colormap").status is Status.CONSISTENT
    report = check_heatmaps(axes, compare="colormap")
    assert report.codes == (IssueCode.COLORMAP_MISMATCH,)
    assert report.issues[0].heatmap_indices == (0, 1, 2)
    assert report.issues[0].actual == {2: report.heatmaps[2].cmap}


def test_seaborn_groups_and_read_only():
    fig, axes = plt.subplots(1, 3)
    sns.heatmap(DATA, ax=axes[0], vmin=0, vmax=12)
    sns.heatmap(DATA, ax=axes[1], vmin=0, vmax=12)
    sns.heatmap(DATA, ax=axes[2], cmap="crest")
    fig.canvas.draw()
    before = snapshot(fig)
    report = check_groups({"a": axes[:2], "b": axes[2:]})
    assert report.groups["a"].status is Status.CONSISTENT
    assert report.groups["b"].status is Status.NOT_COMPARABLE
    assert check_heatmaps(fig).heatmaps_checked == 3  # colorbar axes skipped
    assert snapshot(fig) == before
