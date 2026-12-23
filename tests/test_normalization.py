import matplotlib.pyplot as plt
import pytest
from conftest import DATA
from matplotlib import colors as mcolors
from matplotlib.colors import (
    BoundaryNorm,
    CenteredNorm,
    FuncNorm,
    LogNorm,
    Normalize,
    PowerNorm,
    SymLogNorm,
    TwoSlopeNorm,
)

from wisen_heatmapguard import (
    KNOWN_NORMALIZATIONS,
    IssueCode,
    Severity,
    Status,
    check_heatmaps,
    inspect_heatmap,
)
from wisen_heatmapguard.normalization import describe_norm, format_norm, plain, values_equal


def norm_report(*norms, compare=("normalization",)):
    fig, axes = plt.subplots(1, len(norms))
    for ax, norm in zip(axes, norms):
        ax.imshow(DATA, norm=norm)
    return check_heatmaps(axes, compare=list(compare))


def test_known_normalizations():
    for name in (
        "Normalize",
        "LogNorm",
        "SymLogNorm",
        "TwoSlopeNorm",
        "CenteredNorm",
        "PowerNorm",
        "BoundaryNorm",
        "NoNorm",
        "FuncNorm",
    ):
        assert KNOWN_NORMALIZATIONS[name] is getattr(mcolors, name)


def test_normalize_vs_normalize():
    assert norm_report(Normalize(0, 1), Normalize(5, 9)).status is Status.CONSISTENT


def test_normalize_clip_differs():
    report = norm_report(Normalize(0, 1), Normalize(0, 1, clip=True))
    assert report.codes == (IssueCode.NORMALIZATION_PARAMETER_MISMATCH,)
    assert report.issues[0].details == ("Heatmap 1: Normalize(clip=False)", "Heatmap 2: Normalize(clip=True)")
    assert report.issues[0].property_name == "normalization.clip"


def test_lognorm_vs_normalize():
    report = norm_report(LogNorm(1, 100), Normalize(1, 100))
    assert report.codes == (IssueCode.NORMALIZATION_TYPE_MISMATCH,)
    assert report.issues[0].details == ("Heatmap 1: LogNorm", "Heatmap 2: Normalize")


def test_lognorm_different_limits():
    assert norm_report(LogNorm(1, 100), LogNorm(1, 1000)).status is Status.CONSISTENT
    report = norm_report(LogNorm(1, 100), LogNorm(1, 1000), compare=("limits", "normalization"))
    assert report.codes == (IssueCode.COLOR_LIMIT_MISMATCH,)


def test_twoslope_centers():
    report = norm_report(TwoSlopeNorm(0, -100, 100), TwoSlopeNorm(50, -100, 100))
    assert report.codes == (IssueCode.NORMALIZATION_CENTER_MISMATCH,)
    issue = report.issues[0]
    assert issue.details == ("Heatmap 1: TwoSlopeNorm(vcenter=0)", "Heatmap 2: TwoSlopeNorm(vcenter=50)")
    assert issue.expected == {"vcenter": 0}
    assert issue.actual == {1: {"vcenter": 50}}
    assert "center" in issue.message


def test_twoslope_same_center():
    assert norm_report(TwoSlopeNorm(0, -1, 1), TwoSlopeNorm(0, -5, 5)).status is Status.CONSISTENT


def test_symlog_linthresh():
    report = norm_report(SymLogNorm(1, vmin=-10, vmax=10), SymLogNorm(2, vmin=-10, vmax=10))
    assert report.codes == (IssueCode.NORMALIZATION_PARAMETER_MISMATCH,)
    assert "linthresh" in report.issues[0].property_name


def test_power_gamma():
    report = norm_report(PowerNorm(0.5, 0, 1), PowerNorm(2.0, 0, 1))
    assert report.codes == (IssueCode.NORMALIZATION_PARAMETER_MISMATCH,)
    assert report.issues[0].details[1] == "Heatmap 2: PowerNorm(gamma=2)"


def test_boundary_norm():
    a = BoundaryNorm([0, 10, 20, 40], 256)
    b = BoundaryNorm([0, 15, 20, 40], 256)
    report = norm_report(a, b)
    assert report.codes == (IssueCode.NORMALIZATION_PARAMETER_MISMATCH,)
    assert report.issues[0].details[1] == "Heatmap 2: BoundaryNorm(boundaries=[0, 15, 20, 40])"
    assert norm_report(a, BoundaryNorm([0, 10, 20, 40], 256)).status is Status.CONSISTENT
    extend = norm_report(a, BoundaryNorm([0, 10, 20, 40], 256, extend="both"))
    assert "extend" in extend.issues[0].property_name
    ncolors = norm_report(a, BoundaryNorm([0, 10, 20, 40], 3))
    assert "ncolors" in ncolors.issues[0].property_name


def test_centered_norm():
    assert norm_report(CenteredNorm(0, 5), CenteredNorm(0, 5)).status is Status.CONSISTENT
    center = norm_report(CenteredNorm(0, 5), CenteredNorm(1, 5))
    assert center.codes == (IssueCode.NORMALIZATION_CENTER_MISMATCH,)
    halfrange = norm_report(CenteredNorm(0, 5), CenteredNorm(0, 9))
    assert halfrange.codes == (IssueCode.NORMALIZATION_PARAMETER_MISMATCH,)
    # With the limit check too, a halfrange difference is reported once, as limits.
    both = norm_report(CenteredNorm(0, 5), CenteredNorm(0, 9), compare=("limits", "normalization"))
    assert both.codes == (IssueCode.COLOR_LIMIT_MISMATCH,)


def test_shared_norm_object_is_consistent_even_if_custom():
    class MyNorm(Normalize):
        pass

    shared = MyNorm(0, 1)
    assert norm_report(shared, shared).status is Status.CONSISTENT


def test_custom_norm_unsupported():
    class MyNorm(Normalize):
        pass

    report = norm_report(MyNorm(0, 1), MyNorm(0, 1))
    assert report.codes == (IssueCode.UNSUPPORTED_NORMALIZATION,)
    assert report.issues[0].severity is Severity.INFO
    assert report.status is Status.INCOMPLETE
    info = report.heatmaps[0]
    assert info.norm_type.endswith("MyNorm") and not info.norm_supported
    assert info.norm_parameters == {}


def test_custom_subclass_of_builtin_is_not_the_builtin():
    class MyLog(LogNorm):
        pass

    report = norm_report(MyLog(1, 10), LogNorm(1, 10))
    assert report.codes == (IssueCode.NORMALIZATION_TYPE_MISMATCH,)


def test_funcnorm_parameters_not_readable():
    a = FuncNorm((lambda x: x, lambda x: x), 0, 1)
    b = FuncNorm((lambda x: x**2, lambda x: x**0.5), 0, 1)
    report = norm_report(a, b)
    assert report.codes == (IssueCode.UNSUPPORTED_NORMALIZATION,)


def test_nonorm():
    fig, ax = plt.subplots()
    ax.imshow([[0, 1]], norm=mcolors.NoNorm())
    assert inspect_heatmap(ax).norm_type == "NoNorm"


def test_describe_missing_norm():
    assert describe_norm(None) == ("None", {}, False)


def test_helpers():
    import numpy as np

    assert plain(np.float32(1.5)) == 1.5 and type(plain(np.int64(3))) is int
    assert plain(np.bool_(True)) is True
    assert plain(np.array([1, 2])) == (1, 2)
    assert plain([1, "a"]) == (1, "a")
    assert plain(object) is object
    assert values_equal(float("nan"), float("nan"), 0, 0)
    assert not values_equal(float("nan"), 1.0, 0, 0)
    assert not values_equal((1, 2), (1,), 0, 0)
    assert not values_equal(True, 1, 0, 0)
    assert values_equal("both", "both", 0, 0)
    assert format_norm("Normalize", {}) == "Normalize"
    assert format_norm("BoundaryNorm", {"extend": "both"}) == "BoundaryNorm(extend='both')"


@pytest.mark.parametrize(
    "norm, keys",
    [
        (SymLogNorm(1, vmin=-1, vmax=1), {"linthresh", "clip"}),
        (PowerNorm(0.5), {"gamma", "clip"}),
        (TwoSlopeNorm(0), {"vcenter"}),
        (CenteredNorm(), {"vcenter", "halfrange", "clip"}),
        (BoundaryNorm([0, 1], 2), {"boundaries", "ncolors", "extend", "clip"}),
    ],
)
def test_parameter_keys(norm, keys):
    assert set(describe_norm(norm)[1]) == keys
