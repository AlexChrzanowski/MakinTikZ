"""Test polar plots with adjusted axis limits.

Ideal output should be a sector (i.e. the theta axes doesn't cover 360deg).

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
    ax.set_rmin(1)  # Change the radial axis to only go from 1 to 2
    ax.set_rorigin(0)  # Set the origin of the radial axis to 0
    ax.set_thetamin(0)
    ax.set_thetamax(225)
    ax.set_rticks([1, 1.5, 2])  # Fewer radial ticks
    ax.set_rlabel_position(-22.5)  # Move radial labels away from plotted line

    ax.grid(visible=True)
    ax.set_title("Same plot, but with reduced axis limits", va="bottom")
    return fig


def test() -> None:
    assert_equality(plot, __file__[:-3] + "_reference.tex")
