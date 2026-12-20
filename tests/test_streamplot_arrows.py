"""Streamplot arrowheads should use scalable data-coordinate geometry."""

import matplotlib.pyplot as plt
import numpy as np

import makintikz


def test_streamplot_arrows() -> None:
    fig, ax = plt.subplots()
    try:
        x, y = np.meshgrid(np.linspace(-1, 1, 5), np.linspace(-1, 1, 5))
        ax.streamplot(x, y, np.ones_like(x), np.ones_like(y), color="red")
        code = makintikz.get_tikz_code(figure=fig)
        assert r"\draw[-latex" not in code
        assert r"\path [draw=red, fill=red" in code
        assert "--cycle" in code
    finally:
        plt.close(fig)
