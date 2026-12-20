"""Test errorbar plots in subplots."""

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure

from .helpers import assert_equality

mpl.use("Agg")


def plot() -> Figure:
    states = ["l1c", "l1h", "l2c", "l2h"]
    state_names = ["Layer 1.c", "Layer 1.h", "Layer 2.c", "Layer 2.h"]
    prefixes = ["", "length_"]

    rng = np.random.default_rng(42)
    nums = np.arange(1, 11)

    fig, axes = plt.subplots(nrows=4, ncols=2, sharex=True, sharey=False)
    for i, _state in enumerate(states):
        for j, _prefix in enumerate(prefixes):
            axis = axes[i][j]

            dmean = rng.uniform(0.2, 0.8, size=len(nums))
            dstd = rng.uniform(0.05, 0.15, size=len(nums))
            dmin = dmean - rng.uniform(0.1, 0.2, size=len(nums))
            dmax = dmean + rng.uniform(0.1, 0.2, size=len(nums))

            axis.errorbar(x=nums, y=dmean, yerr=dstd, fmt=".k", lw=3)
            axis.errorbar(
                x=nums,
                y=dmean,
                yerr=[dmean - dmin, dmax - dmean],
                fmt=".k",
                ecolor="gray",
                lw=1,
            )
            axis.set_title(state_names[i] + (", length" if j else ""))
            if i == len(states) - 1:
                axis.set_xlabel("Iterations")

    plt.tight_layout()
    return fig


def test() -> None:
    assert_equality(plot, __file__[:-3] + "_reference.tex")
