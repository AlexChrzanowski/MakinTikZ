"""Test centered bottom-margin figure captions."""

import matplotlib.pyplot as plt

import makintikz


def test_figure_caption() -> None:
    fig, ax = plt.subplots()
    try:
        ax.plot([0, 1], [0, 1])
        ax.set_xlabel("X axis")
        fig.text(0.5, 0.02, "Caption", ha="center", va="bottom", fontsize=8)
        code = makintikz.get_tikz_code(figure=fig)
        assert "$(current bounding box.south)+(0pt,-4pt)$" in code
        assert "scale=0.8,anchor=north" in "".join(code.split())
    finally:
        plt.close(fig)
