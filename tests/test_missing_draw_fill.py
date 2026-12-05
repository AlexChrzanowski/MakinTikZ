"""Test missing draw and fill table columns."""

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure

from .helpers import assert_equality

mpl.use("Agg")


def plot() -> Figure:
    rng = np.random.default_rng(42)
    x = rng.normal(size=20)
    y = rng.normal(size=20)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    colors = mpl.colormaps["viridis"](np.linspace(0, 1, 20))

    axes[0].scatter(
        x,
        y,
        s=100,
        edgecolors=colors,
        facecolors="none",
    )
    axes[0].set_title("draw, no fill")

    axes[1].scatter(
        x,
        y,
        s=100,
        edgecolors="none",
        facecolors=colors,
    )
    axes[1].set_title("fill, no draw")

    return fig


def test() -> None:
    assert_equality(plot, __file__[:-3] + "_reference.tex")
