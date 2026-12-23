import matplotlib.pyplot as plt
import numpy as np
import pytest
from conftest import DATA
from matplotlib import collections as mcollections
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize

from wisen_heatmapguard import HeatmapLookupError, IssueCode, find_heatmaps, inspect_heatmap


def test_imshow_metadata():
    fig, ax = plt.subplots()
    im = ax.imshow(DATA, cmap="viridis", vmin=0, vmax=100)
    fig.colorbar(im, ax=ax, label="Temperature (°C)")
    ax.set_title("Sales")
    info = inspect_heatmap(ax)
    assert (info.vmin, info.vmax) == (0.0, 100.0)
    assert info.cmap == "viridis"
    assert info.cmap_colors == 256
    assert info.cmap_category == "sequential"
    assert info.norm_type == "Normalize"
    assert info.norm_parameters == {"clip": False}
    assert info.norm_supported is True
    assert info.has_colorbar is True
    assert info.colorbar_label == "Temperature (°C)"
    assert info.artist_type == "AxesImage"
    assert info.title == "Sales"
    assert info.index is None
    assert info.label == "Heatmap ? (Sales)"
    assert inspect_heatmap(im) == info


def test_pcolormesh_and_pcolor():
    fig, axes = plt.subplots(1, 2)
    axes[0].pcolormesh(DATA, cmap="coolwarm")
    axes[1].pcolor(DATA)
    info = inspect_heatmap(axes[0])
    assert info.artist_type == "QuadMesh"
    assert (info.vmin, info.vmax) == (10.0, 40.0)
    assert info.cmap_category == "diverging"
    assert info.has_colorbar is False
    assert info.colorbar_label is None
    if hasattr(mcollections, "PolyQuadMesh"):
        assert inspect_heatmap(axes[1]).artist_type == "PolyQuadMesh"
    else:  # Matplotlib < 3.8: pcolor() returns a generic PolyCollection
        with pytest.raises(HeatmapLookupError, match="PolyCollection"):
            inspect_heatmap(axes[1])


def test_left_title_and_horizontal_colorbar():
    fig, ax = plt.subplots()
    im = ax.imshow(DATA)
    ax.set_title("Left", loc="left")
    cb = fig.colorbar(im, ax=ax, orientation="horizontal")
    cb.set_label("Units")
    info = inspect_heatmap(ax)
    assert info.title == "Left"
    assert info.colorbar_label == "Units"


def test_colorbar_without_label():
    fig, ax = plt.subplots()
    fig.colorbar(ax.imshow(DATA), ax=ax)
    info = inspect_heatmap(ax)
    assert info.has_colorbar is True and info.colorbar_label == ""


def test_multiple_mappables_needs_selection():
    fig, ax = plt.subplots()
    first = ax.imshow(DATA)
    second = ax.pcolormesh(DATA, cmap="plasma")
    with pytest.raises(HeatmapLookupError) as info:
        inspect_heatmap(ax)
    assert info.value.code is IssueCode.AMBIGUOUS_HEATMAP_ARTIST
    assert "AxesImage, QuadMesh" in str(info.value)
    assert inspect_heatmap(ax, mappable=second).cmap == "plasma"
    assert inspect_heatmap(ax, mappable=first).artist_type == "AxesImage"
    assert find_heatmaps(ax) == [first, second]


def test_mappable_argument_validation():
    fig, axes = plt.subplots(1, 2)
    other = axes[1].imshow(DATA)
    axes[0].imshow(DATA)
    with pytest.raises(ValueError, match="not a color-mapped heatmap on this axes"):
        inspect_heatmap(axes[0], mappable=other)
    with pytest.raises(TypeError, match="mappable must be"):
        inspect_heatmap(axes[0], mappable="x")
    with pytest.raises(TypeError, match="only together with an Axes"):
        inspect_heatmap(other, mappable=other)


def test_axes_without_heatmap():
    fig, ax = plt.subplots()
    ax.plot([1, 2])
    ax.scatter([1, 2], [1, 2], c=[1, 2])
    with pytest.raises(HeatmapLookupError) as info:
        inspect_heatmap(ax)
    assert info.value.code is IssueCode.UNSUPPORTED_HEATMAP_TYPE
    assert "PathCollection" in str(info.value)
    assert isinstance(info.value, ValueError)


def test_empty_axes():
    fig, ax = plt.subplots()
    with pytest.raises(HeatmapLookupError, match="No supported heatmap"):
        inspect_heatmap(ax)


def test_rgb_images_are_not_heatmaps():
    fig, ax = plt.subplots()
    rgb = ax.imshow(np.zeros((2, 2, 3)))
    with pytest.raises(HeatmapLookupError):
        inspect_heatmap(ax)
    with pytest.raises(HeatmapLookupError, match="RGB"):
        inspect_heatmap(rgb)
    assert find_heatmaps(ax) == []


def test_contours_are_not_heatmaps():
    fig, ax = plt.subplots()
    ax.contourf(np.arange(9).reshape(3, 3))
    with pytest.raises(HeatmapLookupError) as info:
        inspect_heatmap(ax)
    assert info.value.code is IssueCode.UNSUPPORTED_HEATMAP_TYPE


def test_3d_and_other_projections():
    fig = plt.figure()
    ax3d = fig.add_subplot(1, 2, 1, projection="3d")
    x, y = np.meshgrid([0, 1], [0, 1])
    ax3d.plot_surface(x, y, x + y, cmap="viridis")
    moll = fig.add_subplot(1, 2, 2, projection="mollweide")
    moll.pcolormesh(np.linspace(-3, 3, 3), np.linspace(-1.5, 1.5, 3), DATA)
    for ax in (ax3d, moll):
        with pytest.raises(HeatmapLookupError) as info:
            inspect_heatmap(ax)
        assert info.value.code is IssueCode.UNSUPPORTED_HEATMAP_TYPE
    assert "mollweide" in str(info.value)


def test_polar_pcolormesh_supported():
    fig, ax = plt.subplots(subplot_kw={"projection": "polar"})
    ax.pcolormesh(np.linspace(0, 6, 3), [0, 1, 2], DATA)
    assert inspect_heatmap(ax).artist_type == "QuadMesh"


def test_colorbar_axes_rejected_and_skipped():
    fig, ax = plt.subplots()
    cb = fig.colorbar(ax.imshow(DATA), ax=ax)
    with pytest.raises(HeatmapLookupError, match="colorbar"):
        inspect_heatmap(cb.ax)
    assert find_heatmaps(cb.ax) == []
    assert len(find_heatmaps(fig)) == 1


def test_user_supplied_cax_is_recognized():
    fig, (ax, cax) = plt.subplots(1, 2)
    fig.colorbar(ax.imshow(DATA), cax=cax)
    assert len(find_heatmaps(fig)) == 1
    with pytest.raises(HeatmapLookupError, match="colorbar"):
        inspect_heatmap(cax)


def test_invalid_target():
    with pytest.raises(TypeError):
        inspect_heatmap(42)
    with pytest.raises(TypeError):
        find_heatmaps("figure")


def test_unresolved_limits_are_not_invented():
    sm = ScalarMappable(norm=Normalize())
    fig, ax = plt.subplots()
    im = ax.imshow(DATA)
    im.set_norm(Normalize())  # test setup: a norm whose limits are not set yet
    info = inspect_heatmap(ax)
    assert info.vmin is None and info.vmax is None
    assert im.norm.vmin is None  # still not autoscaled
    assert sm.get_clim() == (None, None)


def test_colorbar_state_shared_norm():
    fig, axes = plt.subplots(1, 2)
    norm = Normalize(0, 40)
    first = axes[0].imshow(DATA, norm=norm, cmap="viridis")
    axes[1].imshow(DATA, norm=norm, cmap="viridis")
    fig.colorbar(first, ax=axes, label="Shared")
    second = inspect_heatmap(axes[1])
    assert second.has_colorbar is True
    assert second.colorbar_label == "Shared"


def test_colorbar_state_equal_values_is_unknown():
    fig, axes = plt.subplots(1, 2)
    first = axes[0].imshow(DATA, vmin=0, vmax=40)
    axes[1].imshow(DATA, vmin=0, vmax=40)
    fig.colorbar(first, ax=axes)
    assert inspect_heatmap(axes[1]).has_colorbar is None


def test_colorbar_state_other_mapping_is_not_this_heatmap():
    fig, axes = plt.subplots(1, 2)
    axes[0].imshow(DATA, vmin=0, vmax=40)
    fig.colorbar(axes[1].imshow(DATA, vmin=0, vmax=99), ax=axes[1])
    assert inspect_heatmap(axes[0]).has_colorbar is False


def test_colorbar_state_standalone_scalar_mappable_is_unknown():
    fig, ax = plt.subplots()
    ax.imshow(DATA)
    fig.colorbar(ScalarMappable(norm=Normalize(0, 1)), ax=ax)
    assert inspect_heatmap(ax).has_colorbar is None


def test_removed_colorbar():
    fig, ax = plt.subplots()
    cb = fig.colorbar(ax.imshow(DATA), ax=ax)
    cb.remove()
    assert inspect_heatmap(ax).has_colorbar is False


def test_subfigures():
    fig = plt.figure()
    left, right = fig.subfigures(1, 2)
    a = left.subplots()
    b = right.subplots()
    fig_im = a.imshow(DATA)
    b.imshow(DATA)
    right.colorbar(fig_im, ax=b)
    assert inspect_heatmap(a).has_colorbar is True
    assert len(find_heatmaps(fig)) == 2
    assert len(find_heatmaps(right)) == 1


def test_detached_artist():
    from matplotlib.image import AxesImage

    fig, ax = plt.subplots()
    im = ax.imshow(DATA)
    im.remove()
    assert isinstance(im, AxesImage)
    info = inspect_heatmap(im)
    assert info.title is None
    assert info.has_colorbar is None
