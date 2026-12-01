"""Test strictMarkers."""

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.figure import Figure

from .helpers import assert_equality

mpl.use("Agg")


def plot() -> Figure:
    x = [1, 2, 3, 4, 5]
    y = [2, 3, 1, 4, 2]

    x2 = [10, 12, 13, 7, 15]
    y2 = [2, 3, 1, 4, 2]

    fig = plt.figure()
    plt.plot(x, y, marker="o", markersize=12, linestyle="-", lw=8)  # same size
    plt.plot(x2, y2, marker="o", markersize=22, linestyle="-", lw=20)  # same size
    plt.title("Line Plot with Uniform Marker Size")
    plt.xlabel("X-axis")
    plt.ylabel("Y-axis")

    return fig


def test() -> None:
    assert_equality(plot, __file__[:-3] + "_reference.tex", strict=True)
