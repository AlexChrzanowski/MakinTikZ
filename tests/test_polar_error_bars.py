"""Test error bars for polar plots.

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
    theta = np.arange(0, 2 * np.pi, np.pi / 4)
    r = theta / np.pi / 2 + 0.5

    fig, ax = plt.subplots(subplot_kw={"projection": "polar"})
    assert isinstance(ax, PolarAxes)
    ax.errorbar(theta, r, xerr=0.25, yerr=0.1, capsize=7, fmt="o", c="seagreen")
    ax.set_title("Pretty polar error bars")
    return fig


def test() -> None:
    assert_equality(plot, __file__[:-3] + "_reference.tex")
