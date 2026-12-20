"""Export symmetric logarithmic axes with forward and inverse coordinate maps."""

import matplotlib.pyplot as plt
import pytest

import makintikz


@pytest.mark.parametrize("name", ["x", "y"])
def test_symlog(name: str) -> None:
    fig, ax = plt.subplots()
    try:
        ax.plot([-100, -2, 0, 2, 100], [-100, -2, 0, 2, 100])
        if name == "x":
            ax.set_xscale("symlog", base=2, linthresh=2, linscale=1.5)
        else:
            ax.set_yscale("symlog", base=2, linthresh=2, linscale=1.5)
        code = makintikz.get_tikz_code(figure=fig)
        assert f"{name} coord trafo/.code=" in code
        assert f"{name} coord inv trafo/.code=" in code
        assert "abs(#1)<=2 ? #1/2*3" in code
        assert "abs(#1)<=3 ? #1/3*2" in code
        assert f"{name}tick=" in code
        assert f"{name}ticklabels=" in code
        assert "-100 -100" in code
        assert "0 0" in code
    finally:
        plt.close(fig)


@pytest.mark.parametrize(("threshold", "limit"), [(1e-7, 1e-5), (1, 1e8), (1e5, 1e7)])
def test_symlog_extreme_ranges(threshold: float, limit: float) -> None:
    fig, ax = plt.subplots()
    try:
        ax.set_xscale("symlog", linthresh=threshold)
        ax.plot([-limit, 0, limit], [-1, 0, 1])
        code = makintikz.get_tikz_code(figure=fig)
        for key in ("x coord trafo", "x coord inv trafo"):
            line = next(row for row in code.splitlines() if row.startswith(key))
            assert "/pgf/fpu=true" in line
            assert "/pgf/fpu/output format=fixed" in line
            assert r"\pgfmathsmuggle\pgfmathresult\endgroup" in line
    finally:
        plt.close(fig)
