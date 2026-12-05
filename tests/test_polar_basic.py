"""Test basic polar plotting capabilities.

Note that the degrees symbol (used in theta axis labels) in the test cases will
not be correctly encoded (shows up as replacement character), since we do not
handle encoding in get_tikz_code(). Using save() on an actual polar plot will
result in the intended functionality.
"""

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure
from matplotlib.projections.polar import PolarAxes

from .helpers import assert_equality

mpl.use("Agg")


def plot() -> Figure:
    r = np.arange(0, 2, 0.01)
    theta = 2 * np.pi * r

    fig, ax = plt.subplots(subplot_kw={"projection": "polar"})
    assert isinstance(ax, PolarAxes)
    ax.plot(theta, r)
    ax.set_rmax(2)
    ax.set_rticks([0.5, 1, 1.5, 2])  # Less radial ticks
    ax.set_rlabel_position(-22.5)  # Move radial labels away from plotted line
    ax.grid(visible=True)

    ax.set_title("A line plot on a polar axis", va="bottom")
    return fig


def test() -> None:
    assert_equality(plot, __file__[:-3] + "_reference.tex")
