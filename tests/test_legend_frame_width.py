"""Regression coverage for custom legend borders."""

import matplotlib.pyplot as plt
import pytest

import makintikz


@pytest.mark.parametrize("linewidth", [0.0, 0.5, 3.0])
def test_legend_frame_width(linewidth: float) -> None:
    fig, ax = plt.subplots()
    try:
        ax.plot([0, 1], [0, 1], label="series")
        legend = ax.legend()
        legend.get_frame().set_linewidth(linewidth)
        code = makintikz.get_tikz_code(figure=fig)
        if linewidth == 0:
            assert "draw=none" in code
            assert "line width=0pt" not in code
        else:
            assert f"line width={linewidth:g}pt" in code
    finally:
        plt.close(fig)
