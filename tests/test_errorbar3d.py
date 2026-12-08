"""Regression coverage for 3D error-bar export."""

from typing import TYPE_CHECKING, cast

import matplotlib.pyplot as plt
import numpy as np

import makintikz

if TYPE_CHECKING:
    from mpl_toolkits.mplot3d import Axes3D


def test_errorbar3d_asymmetric_and_caps() -> None:
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    try:
        ax.errorbar(
            [1, 2],
            [2, 3],
            [3, 4],
            xerr=0.2,
            yerr=0.3,
            zerr=np.array([[0.4, 0.5], [0.6, 0.7]]),
            capsize=3,
            ecolor="red",
            elinewidth=2,
            alpha=0.5,
            label="measurements",
        )
        ax.legend()
        code = makintikz.get_tikz_code(figure=fig)
        fig.canvas.draw()
        drawn_code = makintikz.get_tikz_code(figure=fig)
        for output in (code, drawn_code):
            assert "(0.8, 2, 3)" in output
            assert "(1, 1.7, 3)" in output
            assert "(1, 2, 2.6)" in output
            assert "(2, 3, 4.7)" in output
            assert "color=red, opacity=0.5, line width=2pt" in output
            assert "mark=|" in output
            assert "mark=-" in output
            assert output.count(r"\addlegendentry{measurements}") == 1
    finally:
        plt.close(fig)


def test_errorbar3d_errorevery_and_missing_values() -> None:
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    try:
        ax.errorbar(
            [1, 2, 3, 4],
            [0, 0, 0, 0],
            [1, 2, 3, 4],
            zerr=[0.2, 0.4, np.nan, 0.8],
            errorevery=2,
            fmt="none",
        )
        code = makintikz.get_tikz_code(figure=fig)
        assert code.count(r"\addplot3") == 1
        assert "(1, 0, 0.8)" in code
        assert "(1, 0, 1.2)" in code
        assert "nan" not in code
    finally:
        plt.close(fig)
