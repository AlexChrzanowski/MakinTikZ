"""Test centered bottom-margin figure captions."""

import matplotlib.pyplot as plt
import pytest

import makintikz


@pytest.mark.parametrize("y", [0.02, 0.12, -0.05, 0.3])
def test_figure_caption(y: float) -> None:
    fig, ax = plt.subplots()
    try:
        ax.plot([0, 1], [0, 1])
        ax.set_xlabel("X axis")
        fig.subplots_adjust(bottom=0.25)
        fig.text(0.5, y, "Caption", ha="center", va="bottom", fontsize=8)
        code = makintikz.get_tikz_code(figure=fig)
        below_axes = y < ax.get_position().y0
        assert ("$(current bounding box.south)+(0pt,-4pt)$" in code) == below_axes
        if not below_axes:
            return
        assert "scale=0.8,anchor=north" in "".join(code.split())
    finally:
        plt.close(fig)
