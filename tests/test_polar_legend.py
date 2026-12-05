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
    fig = plt.figure()

    fig, ax = plt.subplots(subplot_kw={"projection": "polar"}, facecolor="lightgoldenrodyellow")
    assert isinstance(ax, PolarAxes)

    r = np.linspace(0, 3, 301)
    theta = 2 * np.pi * r
    ax.plot(theta, r, color="tab:orange", lw=3, label="a line")
    ax.plot(0.5 * theta, r, color="tab:blue", ls="--", lw=3, label="another line")
    ax.tick_params(grid_color="palegoldenrod")
    # For polar Axes, it may be useful to move the legend slightly away from the
    # Axes center, to avoid overlap between the legend and the Axes.  The following
    # snippet places the legend's lower left corner just outside the polar Axes
    # at an angle of 67.5 degrees in polar coordinates.
    angle = np.deg2rad(67.5)
    ax.legend(loc="lower left", bbox_to_anchor=(0.5 + np.cos(angle) / 2, 0.5 + np.sin(angle) / 2))
    return fig


def test() -> None:
    assert_equality(plot, __file__[:-3] + "_reference.tex")
