"""Export unlabeled data rectangles with a standalone scalar mappable."""

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

import makintikz


def test_rectangle_colorbar() -> None:
    fig, ax = plt.subplots()
    try:
        mappable = mpl.cm.ScalarMappable(norm=mpl.colors.Normalize(0, 1), cmap="viridis")
        ax.add_patch(Rectangle((0.1, 0.1), 0.2, 0.2, color="purple"))
        ax.add_patch(Rectangle((0.6, 0.6), 0.2, 0.2, color="yellow"))
        fig.colorbar(mappable, ax=ax, ticks=[0, 1], label="Value")
        code = makintikz.get_tikz_code(figure=fig)
        expected_rectangles = 2
        assert code.count("rectangle (axis cs:") == expected_rectangles
        assert "colorbar," in code
        assert "ylabel={Value}" in code
        assert r"\addlegendentry" not in code
    finally:
        plt.close(fig)
