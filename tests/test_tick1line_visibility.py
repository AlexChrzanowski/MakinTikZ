"""Test that the tick marks are invisible.

Tick marks don't show up when tick1line and tick2line visibility=False
(if strict=True), but labels do.
"""

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure

from .helpers import assert_equality

mpl.use("Agg")


def plot() -> Figure:
    # Data for plotting
    t = np.arange(0.0, 2.0, 0.01)
    s = 1 + np.sin(2 * np.pi * t)

    fig, ax = plt.subplots()
    ax.plot(t, s)

    ax.set(xlabel="time (s)", ylabel="voltage (mV)", title="About as simple as it gets, folks")
    ax.grid()

    for tick in ax.xaxis.get_major_ticks():
        tick.tick1line.set_visible(False)
        tick.tick2line.set_visible(False)

    for tick in ax.yaxis.get_major_ticks():
        tick.tick1line.set_visible(False)
        tick.tick2line.set_visible(False)
    return fig


def test() -> None:
    assert_equality(plot, __file__[:-3] + "_reference.tex", strict=True)
