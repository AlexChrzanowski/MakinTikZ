"""Test scatter plots in polar coordinates.

Also tests colormapped values and offset origin.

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
    # Fixing random state for reproducibility
    rng = np.random.default_rng(19680801)

    # Compute areas and colors
    n = 150
    r = 2 * rng.random(n)
    theta = 2 * np.pi * rng.random(n)
    area = 200 * r**2
    colors = theta

    fig, ax = plt.subplots(subplot_kw={"projection": "polar"})
    assert isinstance(ax, PolarAxes)
    ax.scatter(theta, r, c=colors, s=area, cmap="hsv", alpha=0.75)

    ax.set_rorigin(-2.5)
    ax.set_theta_zero_location("W", offset=10)
    return fig


def test() -> None:
    assert_equality(plot, __file__[:-3] + "_reference.tex")
