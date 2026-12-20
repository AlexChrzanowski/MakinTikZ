"""Test strictMarkers."""

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure

from .helpers import assert_equality

mpl.use("Agg")


def plot() -> Figure:
    plt.style.use("ggplot")

    t = np.arange(0.0, 2.0, 0.1)
    s = np.sin(2 * np.pi * t)
    s2 = np.cos(2 * np.pi * t)
    fig = plt.figure(figsize=(4.773, 4.773))  # force fig size to article column width
    plt.plot(t, s, "o-", lw=8)  # linewidth changed
    plt.plot(t, s2, "o-", lw=4.1)
    plt.xlabel("time (s)")
    plt.ylabel("Voltage (mV)")
    plt.title("Simple plot $\\frac{\\alpha}{2}$")

    return fig


def test() -> None:
    assert_equality(plot, __file__[:-3] + "_reference.tex", strict=True)
