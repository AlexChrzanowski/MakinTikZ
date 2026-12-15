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
