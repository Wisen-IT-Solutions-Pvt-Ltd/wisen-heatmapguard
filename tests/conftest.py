import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pytest  # noqa: E402

DATA = [[10, 20], [30, 40]]


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    plt.close("all")


@pytest.fixture
def pair():
    """A figure with two empty axes side by side."""
    fig, axes = plt.subplots(1, 2)
    return fig, axes


def snapshot(fig):
    """Public (and a few private) state that a read-only check must not change."""
    state = {
        "rc": dict(matplotlib.rcParams),
        "stale": fig.stale,
        "figs": plt.get_fignums(),
        "axes": [],
    }
    for ax in fig.axes:
        artists = []
        for a in (*ax.images, *ax.collections):
            cmap = a.get_cmap() if hasattr(a, "get_cmap") else None
            artists.append(
                (
                    id(a),
                    a.get_clim() if hasattr(a, "get_clim") else None,
                    id(getattr(a, "norm", None)),
                    vars(a.norm).copy().keys() if hasattr(a, "norm") else None,
                    id(cmap),
                    getattr(cmap, "name", None),
                    getattr(cmap, "_isinit", None),
                    id(getattr(a, "colorbar", None)),
                    a.get_visible(),
                    a.stale,
                )
            )
        state["axes"].append(
            (
                id(ax),
                ax.get_title(),
                ax.get_xlabel(),
                ax.get_ylabel(),
                ax.get_xlim(),
                ax.get_ylim(),
                ax.stale,
                artists,
            )
        )
    return state
